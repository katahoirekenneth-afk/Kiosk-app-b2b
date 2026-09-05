from fastapi.testclient import TestClient
from main import app

client=TestClient(app)
def test_health(): assert client.get('/health').status_code == 200
def test_simulation_hash_and_conservation():
    r=client.post('/simulate',json={}).json()
    assert len(r['run_hash']) == 64
    assert abs(r['useful_output_j'] + r['losses_j'] - (r['gravity_j']+r['pressure_bound_j']+r['rotation_j']+r['electrical_j'])) < 1e-6

