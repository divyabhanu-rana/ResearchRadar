"""Synthetic offline inputs; not genuine scientific papers or live discoveries."""
from researchradar.models import ResearchPaper


def fixture_papers():
    return [ResearchPaper(id='fixture-network-001', mode='fixture', source='arxiv',
                          source_id='synthetic-network-001', title='Synthetic network diffusion example',
                          abstract='This synthetic fixture describes a graph with nodes and edges. It is not scientific evidence.',
                          source_url='https://arxiv.org/abs/fixture-network-001')]
