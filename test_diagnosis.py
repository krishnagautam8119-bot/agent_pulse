import unittest
from backend.agentpulse.read import incident_evidence

class Evidence(unittest.TestCase):
    def measure(self, times):
        item = dict(trace_id='t', span_id='s', agent_id='coding')
        span = dict(**item, environment='local', start_at='100', end_at='120',
                    status='failed', duration_ms=20)
        spans = [dict(span, trace_id=str(i), end_at=f'{i:03}', status='success',
                      duration_ms=n) for i,n in enumerate(times)]
        spans.extend([dict(span,trace_id='later',status='success'),
                      dict(span,agent_id='other',end_at='010',trace_id='other',status='success'),
                      dict(span,environment='external',end_at='005',trace_id='foreign',status='success'),
                      dict(span,status='success',trace_id='tie',end_at='100'),span])
        incident_evidence([item],spans,'local')
        return item['evidence']

    def test_median(self):
        self.assertEqual(self.measure([2,6,4,100]),dict(source='local',samples=4,median_ms=5,duration_ms=20))

    def test_minimum(self):
        self.assertIsNone(self.measure([4,6])['median_ms'])

    def test_recent(self):
        self.assertEqual(self.measure(range(30))['median_ms'],19.5)

    def test_missing_span(self):
        item=dict(trace_id='absent',span_id='none',agent_id='coding')
        incident_evidence([item],[],'external')
        self.assertIsNone(item['evidence']['duration_ms'])
