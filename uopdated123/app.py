from flask import Flask, request, send_from_directory, jsonify
from flask_cors import CORS
import pandas as pd
import numpy as np
import re
import os
from models import init_db, Patient

# initialize DB sessionmaker once (allow override via DATABASE_URL)
DATABASE_URL = os.environ.get('DATABASE_URL', 'sqlite:///mpkitsw.db')
Session = init_db(DATABASE_URL)

app = Flask(__name__, static_folder='.')
CORS(app)

ALLOWED_EXT = {'.csv', '.xls', '.xlsx'}

def extract_number(value):
    if pd.isna(value):
        return None
    s = str(value).strip()
    m = re.search(r"(\d+\.?\d*)", s)
    return float(m.group(1)) if m else None

def extract_vitals_from_row(row):
    return {
        'heartRate': extract_number(row.get('Heart_Rate')),
        'bloodPressure': extract_number(row.get('Blood_Pressure')),
        'spo2': extract_number(row.get('SpO2')),
        'temperature': extract_number(row.get('Temperature')),
        'respiratoryRate': extract_number(row.get('Respiratory_Rate')),
        'glucoseLevel': extract_number(row.get('Glucose_Level')),
        'ecgAbnormality': (extract_number(row.get('ECG_Abnormality')) or 0)
    }

def calculate_vital_score(vitals):
    score = 0
    readings = []

    def check(name, value, low=None, high=None, weight=1):
        nonlocal score
        if value is None:
            readings.append({'name': name, 'value': 'N/A', 'status': 'normal', 'message': 'Not Available'})
            return
        if low is not None and value < low:
            readings.append({'name': name, 'value': value, 'status': 'abnormal', 'message': f'Below {low}'})
            score += weight
        elif high is not None and value > high:
            readings.append({'name': name, 'value': value, 'status': 'abnormal', 'message': f'Above {high}'})
            score += weight
        else:
            readings.append({'name': name, 'value': value, 'status': 'normal', 'message': 'Normal'})

    check('Heart Rate', vitals['heartRate'], low=60, high=140, weight=2)
    check('Blood Pressure', vitals['bloodPressure'], low=90, high=160, weight=2)
    check('SpO2', vitals['spo2'], low=85, weight=3)
    check('Temperature', vitals['temperature'], high=39, weight=1.5)
    check('Respiratory Rate', vitals['respiratoryRate'], low=12, high=30, weight=1.5)
    check('Glucose Level', vitals['glucoseLevel'], low=70, high=200, weight=1.5)
    if vitals.get('ecgAbnormality') == 1:
        readings.append({'name': 'ECG', 'value': 'Abnormal', 'status': 'abnormal', 'message': 'Abnormal'})
        score += 2
    else:
        readings.append({'name': 'ECG', 'value': 'Normal', 'status': 'normal', 'message': 'Normal'})

    return score, readings

def predict_disease(vitals):
    hr = vitals['heartRate']
    bp = vitals['bloodPressure']
    spo2 = vitals['spo2']
    temp = vitals['temperature']
    rr = vitals['respiratoryRate']
    glucose = vitals['glucoseLevel']
    ecg = vitals['ecgAbnormality']

    if spo2 is not None and spo2 < 90 and hr is not None and hr > 100:
        return 'Respiratory Distress'
    if ecg == 1 and hr is not None and hr > 100:
        return 'Cardiac Arrhythmia'
    if bp is not None and bp > 140 and hr is not None and hr > 90:
        return 'Hypertension'
    if temp is not None and temp > 38 and rr is not None and rr > 20:
        return 'Infection/Fever'
    if glucose is not None and glucose > 180:
        return 'Hyperglycemia'
    if glucose is not None and glucose < 70:
        return 'Hypoglycemia'
    if hr is not None and hr < 60 and bp is not None and bp < 100:
        return 'Bradycardia'
    if spo2 is not None and spo2 < 85:
        return 'Critical Hypoxia'
    return 'General Monitoring'

def get_priority_level(score):
    if score > 8:
        return 'critical'
    if score > 5:
        return 'high'
    if score > 2:
        return 'moderate'
    return 'stable'

def process_dataframe(df):
    patients = []
    for _, row in df.iterrows():
        pid = row.get('Patient_ID') or row.get('PatientId') or 'Unknown'
        vitals = extract_vitals_from_row(row)
        score, readings = calculate_vital_score(vitals)
        disease = (str(row.get('Disease') or '').strip()) or predict_disease(vitals)
        patients.append({'id': pid, 'vitals': vitals, 'score': score, 'readings': readings, 'disease': disease})

    patients.sort(key=lambda x: x['score'], reverse=True)
    for i, p in enumerate(patients, start=1):
        p['rank'] = i
        p['priorityLevel'] = get_priority_level(p['score'])

    counts = {'critical': 0, 'high': 0, 'moderate': 0, 'stable': 0}
    for p in patients:
        counts[p['priorityLevel']] += 1

    return {'patients': patients, 'counts': counts}

@app.route('/')
def index():
    return send_from_directory(os.path.dirname(__file__), 'index.html')

@app.route('/api/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    f = request.files['file']
    if f.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    _, ext = os.path.splitext(f.filename)
    ext = ext.lower()
    if ext not in ALLOWED_EXT:
        return jsonify({'error': 'Unsupported file type'}), 400

    try:
        if ext == '.csv':
            df = pd.read_csv(f)
        else:
            df = pd.read_excel(f)
    except Exception as e:
        return jsonify({'error': f'Failed to read file: {e}'}), 400

    result = process_dataframe(df)
    # persist results to DB
    try:
        session = Session()
        for p in result.get('patients', []):
            pid_str = str(p.get('id'))
            existing = session.query(Patient).filter(Patient.patient_id == pid_str).first()
            if existing:
                # update existing record
                existing.rank = p.get('rank')
                existing.score = float(p.get('score') or 0)
                existing.priority = p.get('priorityLevel') or p.get('priority')
                existing.disease = p.get('disease')
                existing.vitals = p.get('vitals')
            else:
                patient = Patient(
                    patient_id=pid_str,
                    rank=p.get('rank'),
                    score=float(p.get('score') or 0),
                    priority=p.get('priorityLevel') or p.get('priority'),
                    disease=p.get('disease'),
                    vitals=p.get('vitals')
                )
                session.add(patient)
        session.commit()
        session.close()
    except Exception as e:
        # don't fail the upload if DB save fails, but log server-side
        print('DB save failed:', e)

    return jsonify(result)


def patient_to_dict(p):
    return {
        'id': p.id,
        'patient_id': p.patient_id,
        'rank': p.rank,
        'score': p.score,
        'priority': p.priority,
        'disease': p.disease,
        'vitals': p.vitals,
        'uploaded_at': p.uploaded_at.isoformat() if p.uploaded_at else None
    }


@app.route('/api/patients', methods=['GET'])
def list_patients():
    # Pagination and optional priority filter
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
    except ValueError:
        return jsonify({'error': 'page and per_page must be integers'}), 400

    priority = request.args.get('priority')
    session = Session()
    try:
        q = session.query(Patient)
        if priority:
            q = q.filter(Patient.priority == priority)
        total = q.count()
        patients = q.order_by(Patient.rank).offset((page - 1) * per_page).limit(per_page).all()
        return jsonify({'total': total, 'page': page, 'per_page': per_page, 'patients': [patient_to_dict(p) for p in patients]})
    finally:
        session.close()
    return jsonify(result)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)