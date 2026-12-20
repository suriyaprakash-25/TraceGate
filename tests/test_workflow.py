from app.graph.workflow import incident_graph


def test_valid_incident():
    incident = {
        "incident_id": "TEST-001",
        "signal": {
            "name": "test_signal",
            "source": "test_monitor",
            "timestamp": "2026-12-20T10:00:00Z",
            "is_anomaly": True,
        },
        "context": {
            "failure_domain": "data_pipeline",
            "severity": "high",
        },
    }

    result = incident_graph.invoke({"raw_incident": incident})

    assert result["assessment"]["status"] == "confirmed"
    assert result["assessment"]["is_incident"] is True


def test_false_alarm():
    incident = {
        "incident_id": "TEST-002",
        "signal": {
            "name": "normal_signal",
            "source": "test_monitor",
            "timestamp": "2026-12-20T10:00:00Z",
            "is_anomaly": False,
        },
        "context": {},
    }

    result = incident_graph.invoke({"raw_incident": incident})

    assert result["assessment"]["status"] == "false_alarm"


def test_missing_signal():
    incident = {
        "incident_id": "TEST-003",
        "signal": {},
    }

    result = incident_graph.invoke({"raw_incident": incident})

    assert result["assessment"]["status"] == "invalid_input"
