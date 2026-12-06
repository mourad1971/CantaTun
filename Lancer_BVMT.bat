@echo off
cd /d "C:\Users\DELL\Desktop\CantaTun"
start "" http://localhost:8501
"C:\Users\DELL\Desktop\bvmt_app\bvmt_app\venv\Scripts\python.exe" -m streamlit run app.py --server.port 8501
