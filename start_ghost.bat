@echo off
:: ============================================================
:: Ghost3_modify01 起動バッチ
:: 作成者: 八兵衛0321
:: 作成日: 2026-02-22
:: 目的: ghost3.py をダブルクリックで簡単起動するためのバッチ
:: ============================================================

:: このバッチファイルと ghost3.py を同じフォルダに置いてください

cd /d "%~dp0"
echo.
echo =========================================
echo   👻 Ghost3_modify01 を起動します...
echo =========================================
echo.

:: Python が入っているか確認
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python が見つかりません！
    echo.
    echo 以下のURLからPythonをインストールしてください：
    echo https://www.python.org/downloads/
    echo.
    echo インストール時に「Add Python to PATH」に必ずチェックを入れてください！
    pause
    exit /b
)

:: 必要ライブラリをインストール（初回のみ時間がかかります）
echo 📦 必要なライブラリを確認中...
pip install ollama pillow pypdf python-docx watchdog pillow-heif -q

echo.
echo ✅ 準備完了！フォルダ選択画面が開きます。
echo.

:: ghost3.py を起動
python ghost3.py

pause
