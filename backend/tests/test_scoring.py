"""Cricket scoring engine unit tests (M2)."""
from backend.services.cricket_engine import (
    DeliveryInput,
    process_delivery,
    calculate_run_rate,
    format_overs,
    get_run_bucket,
)


def test_dot_single_four_six():
    r0 = process_delivery(DeliveryInput(batter_runs=0), 0, 0)
    assert r0.total_runs == 0 and r0.is_legal and r0.overs_after == "0.1"

    r1 = process_delivery(DeliveryInput(batter_runs=1), 0, 1)
    assert r1.total_runs == 1 and r1.should_rotate_strike and r1.overs_after == "0.2"

    r4 = process_delivery(DeliveryInput(batter_runs=4), 1, 2)
    assert r4.total_runs == 4 and r4.bowler_runs == 4 and r4.overs_after == "0.3"

    r6 = process_delivery(DeliveryInput(batter_runs=6), 5, 3)
    assert r6.total_runs == 6 and r6.bowler_runs == 6 and r6.overs_after == "0.4"


def test_wide_and_noball_do_not_increment_legal_balls():
    wd = process_delivery(DeliveryInput(extra_runs=1, extras_type="wide"), 10, 4)
    assert wd.is_legal is False
    assert wd.legal_balls_after == 4
    assert wd.overs_after == "0.4"
    assert wd.total_runs == 1
    assert wd.bowler_runs == 1

    nb = process_delivery(DeliveryInput(batter_runs=4, extra_runs=1, extras_type="noball"), 11, 4)
    assert nb.is_legal is False
    assert nb.legal_balls_after == 4
    assert nb.overs_after == "0.4"
    assert nb.total_runs == 5
    assert nb.bowler_runs == 5


def test_bye_and_legbye_are_legal_and_not_bowler_runs():
    bye = process_delivery(DeliveryInput(extra_runs=2, extras_type="bye"), 16, 4)
    assert bye.is_legal is True
    assert bye.legal_balls_after == 5
    assert bye.bowler_runs == 0
    assert bye.total_runs == 2

    lb = process_delivery(DeliveryInput(extra_runs=1, extras_type="legbye"), 18, 5)
    assert lb.is_legal is True
    assert lb.legal_balls_after == 6
    assert lb.overs_after == "1.0"
    assert lb.over_completed is True
    assert lb.bowler_runs == 0


def test_wicket_and_over_completion():
    wk = process_delivery(DeliveryInput(is_wicket=True, wicket_type="bowled"), 20, 5)
    assert wk.is_wicket is True
    assert wk.wicket_type == "bowled"
    assert wk.over_completed is True
    assert wk.overs_after == "1.0"


def test_exact_run_rate_uses_legal_balls():
    # 12 overs and 4 balls = 76 legal balls
    assert format_overs(76) == "12.4"
    assert calculate_run_rate(95, 76) == round((95 * 6) / 76, 2)
    assert calculate_run_rate(10, 0) == 0.0


def test_bucket_mapping():
    assert get_run_bucket(0) == "0-5"
    assert get_run_bucket(5) == "0-5"
    assert get_run_bucket(6) == "6-10"
    assert get_run_bucket(10) == "6-10"
    assert get_run_bucket(11) == "11+"
