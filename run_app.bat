@echo off
echo ========================================
echo    DATA INSIGHTS AGENT - CAPSTONE 1
echo ========================================
echo.

cd /d "C:\Users\Sarvar\Documents\Capstone 1 L1"

echo Checking current directory:
echo %cd%
echo.

echo Installing dependencies...
pip install streamlit openai pandas plotly

echo.
echo Starting application...
streamlit run app.py

pause