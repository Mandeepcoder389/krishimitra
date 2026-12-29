# ML Training Guide

Place your real labelled datasets in `datasets/` and run the scripts below when you are ready to train:

1. **Crop Recommendation (Scikit-learn RandomForest)**:
   - Dataset path: `datasets/Crop_recommendation.csv`
   - Columns: `N,P,K,temperature,humidity,ph,rainfall,label`
   - Train: `python ml/crop_recommendation/train.py --data datasets/Crop_recommendation.csv`
   - Evaluate: `python ml/crop_recommendation/evaluate.py --data datasets/Crop_recommendation.csv`

2. **Plant Disease Detection (Keras MobileNetV2 Transfer Learning)**:
   - Dataset path: `datasets/plant_disease/<class_name>/*.jpg`
   - Train: `python ml/disease_detection/train.py --data datasets/plant_disease --epochs 12`
   - Evaluate: `python ml/disease_detection/evaluate.py --data datasets/plant_disease`

Trained models are saved inside `trained_models/` and loaded lazily once per Flask process.
The web app never runs model training on startup and never fabricates predictions if a model file is absent.
