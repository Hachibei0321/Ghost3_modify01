# Ghost3_modify01

> 元コード：[クウキデザインさんのYouTube](https://www.youtube.com/@kuwuki_design) に感謝！  
> 改造：八兵衛0321 (Hachibei0321)

---

## 🇯🇵 日本語

### 概要

ローカルLLM（Ollama）を使って、指定フォルダ内のファイルを自動でAIリネームするツールです。  
元コード（Ghost v55）をベースに、以下の改造を加えています。

### 主な変更点

- **起動時にGUIでフォルダを選択できるように改造**（任意のフォルダを対象にできる）
- **Namingモデルを `qwen3:14b` → `sam860/lfm2.5:1.2b-Q8_0` に変更**（軽量・高速化）

---

### 🚀 はじめての方へ（初心者向けセットアップ）

#### ① Python をインストールする

1. 以下のURLにアクセス  
   👉 https://www.python.org/downloads/
2. 「Download Python」ボタンをクリック
3. インストーラーを起動
4. **⚠️ 必ず「Add Python to PATH」にチェックを入れてから**「Install Now」をクリック

#### ② Ollama をインストールする

1. 以下のURLにアクセス  
   👉 https://ollama.com/download
2. Windows版をダウンロードしてインストール
3. インストール後、コマンドプロンプトで以下を実行してモデルをダウンロード

```bash
ollama pull llava
ollama pull deepseek-r1:14b
ollama pull sam860/lfm2.5:1.2b-Q8_0
```

#### ③ このリポジトリをダウンロードする

1. このページ右上の緑の「Code」ボタン →「Download ZIP」
2. ZIPを解凍して好きな場所に置く

#### ④ デスクトップにショートカットを作って起動する

1. 解凍したフォルダの中の **`start_ghost.bat`** を右クリック
2. 「ショートカットの作成」をクリック
3. できたショートカットをデスクトップに移動
4. **ダブルクリックで起動！** 🎉

> 初回起動時は必要なライブラリを自動インストールするので少し時間がかかります。

---

### 動作確認済み環境

| 項目 | 内容 |
|------|------|
| OS | Windows 11 |
| CPU | AMD Ryzen 9 AI 370HX |
| RAM | 32 GB |
| Ollama | ローカル（127.0.0.1:11434） |

この環境では**快適に動作**しています。

### メモリが少ない場合のアドバイス

| RAM | 推奨設定 |
|-----|----------|
| 32GB以上 | デフォルト設定でOK（llava、deepseek-r1:14b） |
| 16GB前後 | llava:latest のまま、reasoning を小さめのモデルに変更 |
| 8〜12GB | llava:7b → llava:3b に変更、namingも軽量モデルへ |

メモリが少ない場合は `start_ghost.bat` をメモ帳で開いて、最終行を以下のように変更してください：

```bash
python ghost3.py --vision llava:3b --naming sam860/lfm2.5:1.2b-Q8_0
```

### 対応ファイル形式

`.jpg` `.jpeg` `.png` `.webp` `.heic` `.pdf` `.txt` `.md` `.json` `.docx`

### 使用モデル

| 役割 | モデル |
|------|--------|
| Vision（画像解析） | llava:latest |
| Reasoning | deepseek-r1:14b |
| Naming（ファイル名生成） | sam860/lfm2.5:1.2b-Q8_0 |

---

## 🇺🇸 English

### Overview

An AI-powered file renaming tool using local LLMs via Ollama.  
Based on Ghost v55 by [クウキデザイン](https://www.youtube.com/@kuwuki_design), with the following modifications.

### Changes from Original

- **Added GUI folder selector at startup** — you can now target any folder you like
- **Replaced Naming model from `qwen3:14b` to `sam860/lfm2.5:1.2b-Q8_0`** — much faster on CPU-heavy machines

---

### 🚀 Getting Started (For Beginners)

#### ① Install Python

1. Go to 👉 https://www.python.org/downloads/
2. Click "Download Python"
3. Run the installer
4. **⚠️ Make sure to check "Add Python to PATH"** before clicking "Install Now"

#### ② Install Ollama

1. Go to 👉 https://ollama.com/download
2. Download and install the Windows version
3. Open Command Prompt and run:

```bash
ollama pull llava
ollama pull deepseek-r1:14b
ollama pull sam860/lfm2.5:1.2b-Q8_0
```

#### ③ Download this repository

1. Click the green "Code" button on this page → "Download ZIP"
2. Extract the ZIP to any folder you like

#### ④ Create a Desktop Shortcut

1. Right-click **`start_ghost.bat`** in the extracted folder
2. Click "Create Shortcut"
3. Move the shortcut to your Desktop
4. **Double-click to launch!** 🎉

> First launch may take a moment to install required libraries automatically.

---

### Tested Environment

| Item | Detail |
|------|--------|
| OS | Windows 11 |
| CPU | AMD Ryzen 9 AI 370HX |
| RAM | 32 GB |
| Ollama | Local (127.0.0.1:11434) |

Runs **smoothly** in this environment.

### Advice for Lower RAM

| RAM | Recommendation |
|-----|----------------|
| 32GB+ | Default settings work fine |
| 16GB | Keep llava:latest, use smaller reasoning model |
| 8–12GB | Switch llava:7b → llava:3b, use lightweight naming model |

Edit the last line of `start_ghost.bat` with Notepad:

```bash
python ghost3.py --vision llava:3b --naming sam860/lfm2.5:1.2b-Q8_0
```

### Supported File Types

`.jpg` `.jpeg` `.png` `.webp` `.heic` `.pdf` `.txt` `.md` `.json` `.docx`

### Models Used

| Role | Model |
|------|-------|
| Vision | llava:latest |
| Reasoning | deepseek-r1:14b |
| Naming | sam860/lfm2.5:1.2b-Q8_0 |

---

## License

MIT License
