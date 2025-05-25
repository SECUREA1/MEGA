# Voice Changer Web Full Build
from pathlib import Path

# Define README content
readme_text = """# 🎵 Multi-Chain Music NFT Marketplace

This is a full-stack, multi-chain decentralized application (DApp) for uploading, viewing, and purchasing music NFTs using Ethereum (MetaMask), Solana (Phantom), and Cardano (Nami).

## 🌐 Live Demo
Deployed on [Render](https://render.com) – auto-deploy from GitHub.

---

## 🚀 Features

- 🔌 Connect wallets: MetaMask, Phantom, Nami
- 📤 Upload MP3/WAV files as music NFTs
- 🎧 View NFT listings with audio/3D/visual preview
- 🛒 Simulated purchase flow by chain
- 📂 In-memory listing store (extendable to DB)
- 🎯 Flask + Blueprint architecture

---

## 📦 Tech Stack

- Python 3.11 (Flask)
- HTML5 + JS + CSS
- Web3.py / Solana Web3 / Cardano Serialization
- Render Deployment (Dockerized)

---

## 🛠️ Getting Started

### 1. Clone & Install

```bash
git clone https://github.com/YOUR_USERNAME/voice3-marketplace.git
cd voice3-marketplace
pip install -r requirements.txt
