@echo off
cd /d "C:\Users\DELL\Desktop\bvmt_app\bvmt_app"
start "" http://localhost:8502
.\venv\Scripts\python.exe -m streamlit run admin_backoffice.py --server.port 8502
