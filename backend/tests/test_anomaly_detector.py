"""
Unit tests for the weighted sliding-window AnomalyDetector.

These don't spin up Docker/LocalStack — they exercise the detection math
directly with synthetic service snapshots, so they run in CI on every push.

Run with:  pytest backend/tests/test_anomaly_detector.py -v
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from main import AnomalyDetector, SEQ_LEN  # noqa: E402


def healthy_snapshot():
    """A 3-service snapshot with nothing wrong."""
    return {
        svc: {
            "name": svc, "health": 1.0, "cpu": 0.15, "memory": 0.20,
            "error_rate": 0.0, "response_time": 80.0, "status": "healthy",
        }
        for svc in ("auth-svc", "payment-svc", "inventory-svc")
    }


def degraded_snapshot(service="auth-svc"):
    """Same snapshot but one service is badly degraded (crash injected)."""
    snap = healthy_snapshot()
    snap[service] = {
        "name": service, "health": 0.1, "cpu": 0.95, "memory": 0.90,
        "error_rate": 0.8, "response_time": 4000.0, "status": "degraded",
    }
    return snap


def warmed_up_detector():
    d = AnomalyDetector()
    d.warmup([healthy_snapshot() for _ in range(20)])
    return d


def test_warms_up_and_stays_quiet_on_healthy_traffic():
    d = warmed_up_detector()
    for _ in range(SEQ_LEN + 5):
        is_anomaly, confirmed, error, _ = d.detect(healthy_snapshot())
    assert is_anomaly is False
    assert confirmed is False


def test_flags_injected_degradation_as_anomaly():
    d = warmed_up_detector()
    # Fill the window with healthy ticks first so the baseline is established.
    for _ in range(SEQ_LEN):
        d.detect(healthy_snapshot())
    # Now inject a real crash — several ticks of degraded metrics.
    result = None
    for _ in range(5):
        result = d.detect(degraded_snapshot())
    is_anomaly, confirmed, error, feature_scores = result
    assert is_anomaly is True
    assert error > d.threshold
    # error_rate and degradation should be the dominant contributors,
    # since that's what we injected.
    assert feature_scores["error_rate"] > 0
    assert feature_scores["degradation"] > 0


def test_single_tick_spike_does_not_confirm():
    """A lone noisy tick should raise is_anomaly but must NOT be confirmed —
    confirmation requires CONFIRM_TICKS consecutive over-threshold ticks.
    This is what prevents a transient scrape from triggering a real heal."""
    d = warmed_up_detector()
    for _ in range(SEQ_LEN):
        d.detect(healthy_snapshot())

    is_anomaly, confirmed, _, _ = d.detect(degraded_snapshot())
    assert is_anomaly is True
    assert confirmed is False  # only 1 consecutive over-threshold tick so far


def test_confirms_after_consecutive_over_threshold_ticks():
    d = warmed_up_detector()
    for _ in range(SEQ_LEN):
        d.detect(healthy_snapshot())

    confirmed = False
    for _ in range(d.CONFIRM_TICKS):
        is_anomaly, confirmed, _, _ = d.detect(degraded_snapshot())
    assert confirmed is True


def test_consecutive_counter_resets_after_recovery():
    """A single degraded tick stays inside the SEQ_LEN-length sliding window,
    so the weighted error stays elevated for a while even after the service
    recovers — that's intentional (it's what makes the detector resistant
    to one-off jitter in the other direction too). Once enough healthy
    ticks have pushed the bad reading out of the window, the counter must
    fully reset to 0."""
    d = warmed_up_detector()
    for _ in range(SEQ_LEN):
        d.detect(healthy_snapshot())

    d.detect(degraded_snapshot())  # 1 over-threshold tick
    for _ in range(SEQ_LEN):       # enough healthy ticks to clear the window
        d.detect(healthy_snapshot())
    assert d.consecutive_over == 0
