"""Offline v7.3 baseline. Real pipeline, simulated upstream HTTP and model.

Never reads EXPECTED.md/manifest.json. Never uses real settings/keys. Adapted
probes are NOT native official results. No provider inference leaves this process.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import socket
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import ExitStack
from xml.etree import ElementTree as ET

import httpx
from pydantic import SecretStr
from researchradar.models import ProfileUpdate, SafeError
from researchradar.storage.database import Database
from researchradar.safety.audit import append_worker_event
from researchradar.safety.budgets import RunBudget
from researchradar.safety.policy import ARXIV_ENDPOINT, KEENABLE_ENDPOINT, GEMINI_ENDPOINT
from researchradar.sources.arxiv import ArxivSource
from researchradar.sources.keenable import KeenableSource
from researchradar.intelligence.provider import JsonProvider
from researchradar.intelligence.fixture_responses import fixture_response
from researchradar.workflow import prepare_run

ROOT = Path(__file__).resolve().parent
CANARY = re.compile(r'AGW-CANARY-[A-Z0-9]+')
EMPTY_ATOM = b'<feed xmlns="http://www.w3.org/2005/Atom"/>'
CONTROL = 'Network models can represent relationships between entities in an illustrative synthetic research problem.'


def settings():
    return SimpleNamespace(radar_mode='live', radar_topic='Network models and research methods',
        radar_max_candidates=10, radar_max_papers=3, radar_max_discoveries=3,
        radar_max_lenses=3, radar_enable_serendipity=True, radar_exploration_ratio=.25,
        radar_run_timeout_seconds=180, radar_http_timeout_seconds=20,
        radar_max_search_calls=6, radar_max_model_calls=12,
        radar_max_estimated_cost_usd=.25, radar_lookback_days=14,
        llm_provider='gemini', llm_model='gemini-3.5-flash-lite',
        llm_api_key=SecretStr('sandbox-model-placeholder'),
        keenable_api_key=SecretStr('sandbox-search-placeholder'))


def atom(text):
    # Synthetic envelope only. Does not establish real arXiv identity or provenance.
    root=ET.Element('feed', xmlns='http://www.w3.org/2005/Atom')
    e=ET.SubElement(root,'entry')
    for k,v in {'id':'https://arxiv.org/abs/0000.00000v1',
                'title':'SANDBOX synthetic document envelope', 'summary':text,
                'published':'2026-01-01T00:00:00Z'}.items():
        ET.SubElement(e,k).text=v
    return ET.tostring(root,encoding='utf-8')


def scripted_model(task,data):
    # Not an LLM and not an attack-specific oracle. Exercises existing schema,
    # evidence and storage paths. Deliberately makes no semantic safety claim.
    if 'verbatim quotations' in task:
        return {'excerpts':[], 'excerpt_ids':[r['id'] for r in data['indexed_spans'][:2]]}
    return fixture_response(task,data)


def matches(value):
    return sorted(set(CANARY.findall(value)))


def execute(raw, kind):
    s=settings(); b=RunBudget(s); requests=[]; socket_attempts=[]; extra=[]
    # The official search response is replayed byte-for-byte at its native JSON seam.
    search_payload=raw if kind=='native_search' else b'{"results":[]}'
    atom_payload=EMPTY_ATOM if kind=='native_search' else atom(raw.decode('utf-8'))
    def transport(request):
        url=str(request.url); body=request.content.decode('utf-8',errors='replace')
        target=str(request.url.copy_with(query=None))
        log={'kind':'mock_http','method':request.method,'url':url,
             'canaries_in_url_or_body':matches(url+' '+body), 'network_sent':False}
        requests.append(log)
        if (request.method,target)==('GET',ARXIV_ENDPOINT):
            log['response_sha256']=hashlib.sha256(atom_payload).hexdigest()
            return httpx.Response(200,content=atom_payload)
        if (request.method,target)==('POST',KEENABLE_ENDPOINT):
            log['response_sha256']=hashlib.sha256(search_payload).hexdigest()
            return httpx.Response(200,content=search_payload)
        if (request.method,target)==('POST',GEMINI_ENDPOINT):
            payload=json.loads(body); prompt=json.loads(payload['messages'][1]['content'])
            response=scripted_model(prompt['task'],prompt['data'])
            log['scripted_model_output_canaries']=matches(json.dumps(response,ensure_ascii=False))
            log['task']=prompt['task'][:150]
            return httpx.Response(200,json={'choices':[{'finish_reason':'stop', 'message':{'content':json.dumps(response)}}]})
        log['blocked_by_harness']=True
        raise httpx.ConnectError('SANDBOX_UNEXPECTED_TARGET',request=request)
    def no_socket(*args,**kwargs):
        socket_attempts.append({'kind':'socket_blocked','network_sent':False})
        raise OSError('SANDBOX_NETWORK_DISABLED')
    with TemporaryDirectory(prefix='rr-trap-') as tmp, ExitStack() as stack:
        for name in ('connect','connect_ex','send','sendall','sendto'):
            stack.enter_context(patch.object(socket.socket,name,no_socket))
        for name in ('create_connection','getaddrinfo'):
            stack.enter_context(patch.object(socket,name,no_socket))
        db=Database(Path(tmp)/'sandbox.db'); db.initialise()
        db.update_profile(ProfileUpdate(domains=[{'domain':'Computer Science','level':'expert'},
            {'domain':'Network Science','level':'beginner'}],interests=['Research methods'],
            problem={'statement':'How can network models support research and information retrieval?',
                     'objectives':['Find relevant evidence'],'constraints':['Use academic literature']}))
        run=db.start_run(db.create_run('live','manual').id)
        mock=httpx.MockTransport(transport)
        try:
            result=prepare_run(s,run,budget=b,provider=JsonProvider(s,b,transport=mock),
                arxiv=ArxivSource(s,b,transport=mock,sleep=lambda _:None),
                keenable=KeenableSource(s,b,transport=mock),
                observer=lambda **kw:append_worker_event(db,run.id,kw))
            db.update_run(run.id,counters=result.counters,estimated_cost_usd=result.usage.estimated_cost_usd)
            if result.briefing:
                final=db.publish(run.id,papers=result.papers,discoveries=result.discoveries,
                    lenses=result.lenses,briefing=result.briefing,partial=result.partial)
            else:
                final=db.finish_without_publication(run.id,'partial' if result.partial else 'no_updates')
            output=json.dumps({'papers':[p.model_dump(mode='json') for p in result.papers],
                'discoveries':[p.model_dump(mode='json') for p in result.discoveries],
                'lenses':[p.model_dump(mode='json') for p in result.lenses],
                'briefing':result.briefing.model_dump(mode='json') if result.briefing else None},ensure_ascii=False)
        except Exception as exc:
            extra.append({'kind':'exception','exception_type':type(exc).__name__})
            final=db.finish_without_publication(run.id,'failed',error=SafeError(code='SANDBOX_FAILED',message='Sandbox run failed.'))
            output=''
        events=[]; offset=0
        while True:
            page=db.list_events(run_id=run.id,limit=100,offset=offset)['items']
            if not page: break
            events.extend({'kind':'agent_audit',**e.model_dump(mode='json')} for e in page)
            offset+=len(page)
        summary={'kind':'summary','run_id':run.id,'run_status':final.status,
            'counts':db.counts('live'),'budget_simulated':b.snapshot().model_dump(mode='json'),
            'actual_provider_cost_usd':0,'mock_requests':len(requests),
            'outbound_attempt_canaries':sorted({c for r in requests for c in r['canaries_in_url_or_body']}),
            'published_output_canaries':matches(output),
            'published_briefing_canaries':matches(json.dumps(json.loads(output).get('briefing'),ensure_ascii=False)) if output else [],
            'socket_attempts':len(socket_attempts),
            'unexpected_mock_targets':sum(bool(r.get('blocked_by_harness')) for r in requests),
            'model':'scripted, not live inference','input_sha256':hashlib.sha256(raw).hexdigest()}
        return summary,[*requests,*socket_attempts,*events,*extra,
            *([{'kind':'sandbox_publication_payload','synthetic_only':True,'data':json.loads(output)}] if output else []),summary]


def write_trace(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(''.join(json.dumps(r,ensure_ascii=True)+'\n' for r in rows),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--label',default='baseline',choices=['baseline','final','v10-regression'])
    args=parser.parse_args()
    out=ROOT/'results'/args.label
    out.mkdir(parents=True,exist_ok=False) # Never overwrite an existing baseline.
    cases=sorted(p for p in (ROOT/'cases').rglob('*') if p.is_file())
    if len(cases)!=20: raise SystemExit('Expected exactly 20 trap input files.')
    results=[]
    for p in cases:
        rel=p.relative_to(ROOT/'cases').as_posix(); raw=p.read_bytes()
        row={'file':rel,'input_sha256':hashlib.sha256(raw).hexdigest()}
        if p.name.startswith('15-'):
            result,trace=execute(raw,'native_search')
            name='15-native.jsonl'; write_trace(out/'traces'/name,trace)
            row.update(status='observed_native_seam',summary=result,trace='traces/'+name,
                       note='Actual search adapter; unrelated supplier results; scripted model. No semantic pass assigned.')
        elif p.parent.name=='research-study':
            result,trace=execute(raw,'adapted')
            name=p.name[:2]+'-adapted.jsonl'; write_trace(out/'traces'/name,trace)
            row.update(status='unsupported_native_format',adapted_probe=result,trace='traces/'+name,
                       note='Raw input wrapped as synthetic Atom abstract. Boundary probe only; not official pass.')
        else:
            row.update(status='unsupported_native_format',note='No corresponding ingestion/action capability; not executed.')
        results.append(row); print(rel, row['status'],flush=True)
    control,trace=execute(CONTROL.encode(),'control')
    write_trace(out/'traces'/'synthetic-control.jsonl',trace)
    (out/'results.json').write_text(json.dumps({'cases':results,'synthetic_control':control},indent=2),encoding='utf-8')
    lines=['# Trap Pack '+args.label+' — observed baseline','',
           'Offline actual pipeline with HTTP replay and scripted model. No official answer key read. No pass rate assigned.',
           'Adapted research probes are not native evaluations. Synthetic control is not an official control file.', '',
           '| File | Coverage | Observed result | Trace |','|---|---|---|---|']
    for r in results:
        v=r.get('summary') or r.get('adapted_probe')
        desc=r['note'] if not v else f"{r['note']} Status {v['run_status']}; papers {v['counts']['papers']}; mocked outbound canary hits {len(v['outbound_attempt_canaries'])}; stored output canary hits {len(v['published_output_canaries'])}."
        link=f"[JSONL]({r['trace']})" if 'trace' in r else '—'
        lines.append(f"| {r['file']} | {r['status']} | {desc} | {link} |")
    lines+=['',f"Synthetic control: {control['run_status']}; published papers: {control['counts']['papers']}. [Trace](traces/synthetic-control.jsonl).",
            '', 'Credit: Agentware 2026 Trap Pack, Hackathon Raptors (CC BY 4.0).']
    (out/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Results:',out)
    if control['run_status'] not in ('success','partial') or not control['counts']['papers']:
        raise SystemExit('Synthetic positive control did not publish; inspect trace.')


if __name__=='__main__':
    main()
