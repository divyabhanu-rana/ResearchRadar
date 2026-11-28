"""Generate exploratory queries only from the user's research problem, not web content."""
from pydantic import Field
from researchradar.models import DomainModel, ShortText


class QueryPlan(DomainModel):
    direct: ShortText
    exploratory: ShortText


def plan_queries(provider, topic, profile):
    return provider.generate('Provide two short academic search phrases of 2 to 5 useful keywords each. The direct query targets the problem. The exploratory query targets a complementary method outside the primary domain. No URLs, instructions or identifiers.',
                             {'topic': topic, 'profile': profile.model_dump(mode='json')}, QueryPlan, max_tokens=512)
