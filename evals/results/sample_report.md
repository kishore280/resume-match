# Resume match: AI Engineer, Agent Workflows (Bengaluru, hybrid)
**Recommendation: Shortlist**  |  **Score: 87 / 100**

- Score 87. Every must-have has at least partial evidence.
- Confirm before the interview: Work in Bengaluru with a hybrid work arrangement..

## Score breakdown
| Component | Points | Max | Basis |
|---|---|---|---|
| must_have | 26.0 | 30.0 | 4 demonstrated, 2 partial |
| nice_to_have | 8.7 | 10.0 | 2 demonstrated, 1 partial |
| experience | 18.8 | 25.0 | rated 3 of 4 |
| domain | 15.0 | 15.0 | rated 4 of 4 |
| impact | 15.0 | 15.0 | rated 4 of 4 |
| stability | 3.8 | 5.0 | rated 3 of 4 |

## Requirement evidence
### r1 (must): Work in Bengaluru with a hybrid work arrangement.
**absent**. The resume does not demonstrate a Bengaluru location or willingness for hybrid work. The resume is silent on location.

### r2 (must): 3+ years of professional software engineering experience with Python.
**demonstrated**. Python is used as the main language in both roles, from Jul 2021 to Present (about 5 years). Work includes production APIs and a FastAPI service.
> "Built REST APIs in Python and Postgres for a reporting product used by 120 customers."
> "Owned the Python FastAPI service, a Postgres schema and a Redis queue; added tracing with OpenTelemetry."

### r3 (must): Built and shipped LLM applications to production that use tool calling, retrieval, or multi-step agents.
**demonstrated**. The candidate designed and shipped a multi-step agent with tool calling and LangGraph. It has a measured production outcome. Retrieval appears through cached retrieval results.
> "Designed and shipped a multi-step shipment-exception agent using tool calling and LangGraph; it now resolves 38% of exception tickets without human help."
> "caching retrieval results"

### r4 (must): Design, run, and own the reliability of LLM-based agents in production.
**partial**. The candidate owned the service and added tracing, and the summary states a reliability focus. The resume does not demonstrate on-call, incident ownership, fallbacks, retries or failure-case handling.
> "Owned the Python FastAPI service, a Postgres schema and a Redis queue; added tracing with OpenTelemetry."
> "[PRONOUN] focus is reliability."

### r5 (must): Evaluate LLM output quality using test sets, regression checks, and metrics.
**demonstrated**. The candidate built an eval harness with a labeled set and CI regression checks. The checks caught prompt regressions. Named quality metrics such as accuracy are not stated.
> "Built an evaluation harness with 400 labeled tickets and regression checks in CI; caught 6 prompt regressions before release."

### r6 (must): Backend fundamentals: APIs, queues, databases, and observability.
**demonstrated**. The resume shows REST APIs, Postgres, a Redis queue, Celery background jobs and OpenTelemetry tracing.
> "Built REST APIs in Python and Postgres for a reporting product used by 120 customers."
> "Introduced background job processing with Celery, reducing report latency from 40 s to 6 s."
> "Owned the Python FastAPI service, a Postgres schema and a Redis queue; added tracing with OpenTelemetry."

### r7 (must): Work closely with product and backend engineers on agent workflows.
**partial**. The summary states close work with product and backend teams. The bullets do not give a concrete example of cross-functional delivery.
> "[PRONOUN] works closely with product and backend teams"

### r8 (nice): Experience with workflow orchestration tools such as Temporal, Airflow, or LangGraph.
**partial**. LangGraph is used for a multi-step agent. The resume does not demonstrate durable workflows, Temporal or Airflow. Celery is used for background jobs.
> "using tool calling and LangGraph"
> "Introduced background job processing with Celery"

### r9 (nice): Background in logistics, supply chain, or operations.
**demonstrated**. The candidate works at a logistics company on a shipment-exception agent for exception tickets, which is back-office operations work.
> "Machine Learning Engineer, RouteWise Logistics (Jan 2023 - Present)"
> "multi-step shipment-exception agent"

### r10 (nice): Experience reducing LLM cost or latency.
**demonstrated**. The candidate cut LLM cost by 45% with model routing and caching, and the figure is measured.
> "Cut LLM cost per ticket by 45% by routing simple cases to a smaller model and caching retrieval results."

## Dimension ratings
- **experience**: 3 of 4. About 5 years of Python engineering, with about 4 years of owned LLM agent work in the latest role, which fits a mid-to-senior role.
- **domain**: 4 of 4. The candidate works on a logistics exception-handling agent, which is close to the back-office logistics automation in this role.
- **impact**: 4 of 4. The resume gives several measured outcomes: 38% of tickets resolved, 45% cost cut, 6 regressions caught and a latency cut from 40 s to 6 s.
- **stability**: 3 of 4. The timeline is continuous with no gaps: about 1.5 years at Finlytics, then about 4 years at RouteWise and still there.

## Concerns and warnings
- The resume does not state a location or work authorization, so the Bengaluru hybrid requirement is unverified.
- The resume gives no evidence of on-call, incident handling, fallbacks or retries for the agent in production.
- The summary says 4 years of experience. The dated roles run from Jul 2021 to Present, which is longer than 4 years by the current date. The two figures do not match.
- The 38% resolution figure has no stated baseline, time period or ticket volume.
- The resume gives no named quality metrics such as precision or accuracy for the evals.
- Keyword check disagrees with the model on 'Design, run, and own the reliability of LLM-based agents in production.' (credited without keywords).
- Keyword check disagrees with the model on 'Work closely with product and backend engineers on agent workflows.' (credited without keywords).

## Interview questions
- **r4**: Describe a production failure of the shipment-exception agent. How did you detect it, fix it and prevent it from happening again?
  - Strong answer shows: Real incident ownership, with monitoring, alerts, fallbacks, retries and post-incident changes based on production data.
- **r4**: What happens when a tool call fails or the model returns bad output? When does the agent hand the ticket to a human?
  - Strong answer shows: Clear design of error handling, retry limits, escalation rules and safe failure modes.
- **r5**: Which metrics did you track in your eval harness? How did you choose the 400 labeled tickets and keep them current?
  - Strong answer shows: Named metrics such as task success rate or accuracy, a sound dataset method and a plan for drift.
- **r7**: Give an example of a requirement from a product manager that you turned into an agent feature. How did you work with backend engineers?
  - Strong answer shows: Concrete cross-functional delivery, with trade-offs and a shipped result.
- **r1**: Where are you based now? Can you work from the Bengaluru office on a hybrid schedule?
  - Strong answer shows: A clear confirmation of location or relocation and a hybrid arrangement.
- **impact**: How was the 38% ticket resolution rate measured? What were the baseline, the period and the ticket volume?
  - Strong answer shows: A sound measurement method, honest context and personal ownership of the result.

_Models: fast = claude-haiku-5-5, strong = claude-sonnet-5-5. Decision support only. A person makes the hiring decision._