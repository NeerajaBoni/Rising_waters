
import joblib
import numpy as np
import pandas as pd
from flask import Flask, request, jsonify
from pathlib import Path
from sklearn.preprocessing import StandardScaler

app = Flask(__name__)

# Load the trained XGBoost model
model = joblib.load('xgboost_model.pkl')

# Load the fitted scaler if available, otherwise fall back to the original training dataset
scaler_path = Path('scaler.pkl')
if scaler_path.exists():
    scaler = joblib.load(scaler_path)
else:
    data_path = Path('flood dataset.xlsx')
    if data_path.exists():
        dataset = pd.read_excel(data_path)
        x = dataset.iloc[:, 2:9].values
        scaler = StandardScaler().fit(x)
    else:
        scaler = None

@app.route('/', methods=['GET'])
def home():
    return jsonify({
        "message": "Flood Risk Prediction API",
        "available_endpoints": {
            "GET /": "This help message",
            "GET /features": "Detailed feature explanations and ranges",
            "GET /test": "Test prediction with sample data",
            "POST /predict": "Make prediction with feature array [7 numbers]",
            "POST /predict-named": "Make prediction with named features"
        },
        "quick_start": {
            "method": "POST /predict",
            "example_payload": {
                "features": [25, 1200, 150, 180, 200, 160, 28]
            },
            "response": {
                "prediction": 0,
                "prediction_label": "NO FLOOD RISK or FLOOD RISK"
            }
        },
        "alternative_method": {
            "method": "POST /predict-named",
            "example_payload": {
                "Cloud Cover": 25,
                "ANNUAL": 1200,
                "Jan-Feb": 150,
                "Mar-May": 180,
                "Jun-Sep": 200,
                "Oct-Dec": 160,
                "avgjune": 28
            },
            "note": "Use named features if you find the array format confusing"
        }
    })

@app.route('/favicon.ico')
def favicon():
    return '', 204

@app.route('/features', methods=['GET'])
def features_info():
    """Explain what each feature means"""
    return jsonify({
        "message": "Flood Risk Prediction - Feature Descriptions",
        "total_features": 7,
        "features": [
            {
                "name": "Cloud Cover",
                "description": "Percentage of sky covered by clouds",
                "unit": "%",
                "typical_range": "0-100"
            },
            {
                "name": "ANNUAL",
                "description": "Total annual rainfall",
                "unit": "mm",
                "typical_range": "800-2400"
            },
            {
                "name": "Jan-Feb",
                "description": "Rainfall in January-February",
                "unit": "mm",
                "typical_range": "50-300"
            },
            {
                "name": "Mar-May",
                "description": "Rainfall in March-May (Spring)",
                "unit": "mm",
                "typical_range": "100-400"
            },
            {
                "name": "Jun-Sep",
                "description": "Rainfall in June-September (Monsoon)",
                "unit": "mm",
                "typical_range": "250-800"
            },
            {
                "name": "Oct-Dec",
                "description": "Rainfall in October-December (Post-Monsoon)",
                "unit": "mm",
                "typical_range": "100-400"
            },
            {
                "name": "avgjune",
                "description": "Average temperature in June",
                "unit": "°C",
                "typical_range": "25-35"
            }
        ]
    })

@app.route('/test', methods=['GET'])
def test_prediction():
    """Test the API with sample data"""
    sample_features = [25, 1200, 150, 180, 200, 160, 28]
    
    features_array = np.array(sample_features).reshape(1, -1)
    
    if scaler is not None:
        scaled_features = scaler.transform(features_array)
    else:
        scaled_features = features_array
    
    prediction = model.predict(scaled_features)
    probability = model.predict_proba(scaled_features)
    
    return jsonify({
        "message": "Test Prediction Result",
        "input_features": {
            "Cloud Cover": sample_features[0],
            "ANNUAL": sample_features[1],
            "Jan-Feb": sample_features[2],
            "Mar-May": sample_features[3],
            "Jun-Sep": sample_features[4],
            "Oct-Dec": sample_features[5],
            "avgjune": sample_features[6]
        },
        "prediction": int(prediction[0]),
        "prediction_label": "FLOOD RISK" if int(prediction[0]) == 1 else "NO FLOOD RISK",
        "confidence": float(max(probability[0])) * 100
    })

@app.route('/predict-named', methods=['POST'])
def predict_named():
    """Alternative endpoint: accept features with names instead of array"""
    try:
        data = request.get_json(force=True)
        
        feature_names = ["Cloud Cover", "ANNUAL", "Jan-Feb", "Mar-May", "Jun-Sep", "Oct-Dec", "avgjune"]
        features = []
        
        for name in feature_names:
            if name not in data:
                return jsonify({
                    "error": f"Missing feature: {name}",
                    "required_features": feature_names
                }), 400
            try:
                features.append(float(data[name]))
            except (ValueError, TypeError):
                return jsonify({"error": f"Feature '{name}' must be a number"}), 400
        
        features_array = np.array(features).reshape(1, -1)
        
        if scaler is not None:
            scaled_features = scaler.transform(features_array)
        else:
            scaled_features = features_array
        
        prediction = model.predict(scaled_features)
        probability = model.predict_proba(scaled_features)
        
        return jsonify({
            "prediction": int(prediction[0]),
            "prediction_label": "FLOOD RISK" if int(prediction[0]) == 1 else "NO FLOOD RISK",
            "confidence": float(max(probability[0])) * 100,
            "features_received": dict(zip(feature_names, features))
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/predict', methods=['POST'])
def predict():
    if not request.is_json:
        return jsonify({"error": "Request must be JSON"}), 400

    data = request.get_json(force=True)

    # The input should be a list of 7 numerical features
    try:
        features = np.array(data['features']).reshape(1, -1)
        if len(features[0]) != 7:
            return jsonify({"error": "Features array must contain exactly 7 values"}), 400
    except KeyError:
        return jsonify({"error": "Missing 'features' key in JSON payload. Use POST /predict-named for named features"}), 400
    except (ValueError, TypeError):
        return jsonify({"error": "'features' must be a list of 7 numbers"}), 400

    # Scale the input features using the same scaler fitted during training.
    if scaler is not None:
        scaled_features = scaler.transform(features)
    else:
        scaled_features = features

    # Make prediction
    prediction = model.predict(scaled_features)
    probability = model.predict_proba(scaled_features)

    # Convert prediction to a standard Python type for JSON serialization
    result = int(prediction[0])

    return jsonify({
        "prediction": result,
        "prediction_label": "FLOOD RISK" if result == 1 else "NO FLOOD RISK",
        "confidence": float(max(probability[0])) * 100,
        "input_features_count": len(features[0])
    })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
