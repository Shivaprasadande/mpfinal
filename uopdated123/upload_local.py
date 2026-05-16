import requests
import os

url = 'http://127.0.0.1:5000/api/upload'
# absolute path to the provided CSV in Downloads
csv_path = r'C:\Users\INDIAN\Downloads\edge_healthcare_dataset_updated.csv'
print('Uploading', csv_path, 'to', url)
with open(csv_path, 'rb') as f:
    files = {'file': (os.path.basename(csv_path), f)}
    r = requests.post(url, files=files)
    print('Status:', r.status_code)
    try:
        print(r.json())
    except Exception:
        print(r.text)
