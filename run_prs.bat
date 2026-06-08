@echo off
echo Pandemic Resilience System (PRS) - Quick Start
echo ==============================================
echo.

REM Check if virtual environment exists, if not create one
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Install or update dependencies
echo Installing/updating dependencies...
pip install -r requirements.txt

REM Run the setup script
echo Running setup script...
python setup.py

echo.
echo Done!
