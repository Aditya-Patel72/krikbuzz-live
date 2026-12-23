"""Predictions routes (M4)."""
from flask import Blueprint, request, jsonify
from backend.models import Prediction
from backend.services.auth_service import require_auth, get_current_user
from backend.services.prediction_service import submit_prediction

prediction_bp = Blueprint("predictions", __name__, url_prefix="/api/matches")


@prediction_bp.post("/<string:match_id>/predictions")
@require_auth
def create_prediction(match_id: str):
    user = get_current_user()
    data = request.get_json(silent=True) or {}

    try:
        innings = int(data.get("innings", 1))
        over = int(data.get("over"))
    except (TypeError, ValueError):
        return jsonify({"error": "Fields 'innings' and 'over' must be integers."}), 400

    bucket = str(data.get("bucket", "")).strip()
    pred, err, status = submit_prediction(
        user_id=user.id,
        match_id=match_id,
        innings_number=innings,
        over_number=over,
        bucket=bucket,
    )
    if err:
        return jsonify({"error": err}), status
    return jsonify({"prediction": pred.to_dict()}), 201


@prediction_bp.get("/<string:match_id>/predictions")
@require_auth
def list_my_predictions(match_id: str):
    user = get_current_user()
    preds = (
        Prediction.query.filter_by(match_id=match_id, user_id=user.id)
        .order_by(Prediction.innings_number.desc(), Prediction.over_number.desc())
        .all()
    )
    return jsonify({"predictions": [p.to_dict() for p in preds]}), 200
