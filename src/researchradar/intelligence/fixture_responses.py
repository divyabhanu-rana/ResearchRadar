"""Deterministic synthetic responses; never used in live mode."""
def fixture_response(task, data):
    if 'two short academic search phrases' in task:
        return {'direct':'synthetic network', 'exploratory':'synthetic graph'}
    if 'Rank the candidates' in task:
        return {'items':[{'paper_id':p['paper_id'],'score':.8,'reason':'Synthetic relevance for pipeline testing only.'} for p in data['candidates']]}
    if 'verbatim quotations' in task:
        return {'excerpts':[data['abstract']]}
    if 'Suggest unfamiliar research concepts' not in task:
        raise ValueError('UNKNOWN_FIXTURE_TASK')
    evidence = data['evidence'][0]['id']
    profile = data['profile']
    anchors = [d['domain'] for d in profile['domains'] if d['level'] in ('intermediate','advanced','expert')]
    anchor = anchors[0] if anchors else None
    target = next((d['domain'] for d in profile['domains'] if d['level'] in ('beginner','unfamiliar')), 'Network science')
    if target.casefold() in {a.casefold() for a in anchors}:
        target = 'Synthetic systems science'
    if target.casefold() in {a.casefold() for a in anchors}:
        return {'discoveries':[], 'lenses':[]}
    limits = ['Synthetic example only; no actual scientific applicability is asserted.']
    bridges = [] if not anchor else [{
        'familiar_domain':anchor,'familiar_concept':'Relationships between entities',
        'unfamiliar_domain':target,'unfamiliar_concept':'Graph edges',
        'mapping':[{'familiar':'Interaction','unfamiliar':'Edge'}],
        'explanation':'Synthetic illustration of an analogy between interactions and edges.',
        'relationship_type':'analogy','limitations':limits,'evidence_ids':[evidence]}]
    discoveries = [{'title':'Synthetic graph concept','concept':'Graph edges','domain':target,
                    'summary':'Synthetic concept for integration tests only.','relevance_reason':'Demonstrates cross-domain output structure.',
                    'score':.7,'evidence_ids':[evidence],'bridges':bridges,'limitations':limits}]
    lenses = []
    if profile['problem'] and anchor:
        lenses.append({'title':'Synthetic interdisciplinary lens','disciplines':[anchor,target],
            'problem_component':'Illustrative relationships','rationale':'Synthetic example of a possible analogy.',
            'potential_application':'Could represent interactions as graph edges in a toy model.',
            'score_breakdown':dict(relevance=.7,evidence_strength=.1,complementarity=.6,feasibility=.6,accessibility=.7),
            'evidence_ids':[evidence],'bridges':bridges,'limitations':limits,
            'pathway':{'research_question':'Can a toy graph represent these illustrative relationships?',
                       'hypothesis':None,'methods':['Construct a synthetic graph'], 'required_data':['Synthetic edges'],
                       'required_expertise':[anchor,target],'evaluation_criteria':['Check toy graph consistency'],
                       'limitations':limits,'evidence_ids':[evidence]}})
    return {'discoveries':discoveries,'lenses':lenses}
