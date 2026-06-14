# Lex AI ⚖️
**Modernizing the Indian Legal Ecosystem through Artificial Intelligence**

*Lex AI is an advanced, AI-powered platform built to digitize, automate, and simplify the complex workflows of the judicial system. By bridging the gap between traditional legal paperwork and modern digital intelligence, Lex AI empowers lawyers, judges, and clients to manage documents, leverage semantic legal search, and streamline their daily operations.*

---

## ✨ Core Features

- **🤖 Intelligent Legal Chatbot (RAG)**  
  Ask complex legal questions and get highly accurate, context-aware answers backed by the Indian Penal Code. Powered by LangChain, FAISS, and Huggingface embeddings.

- **📄 AI Document Processing**  
  Instantly upload and summarize lengthy, complex legal documents. Break down language barriers by translating case files into regional languages.

- **📅 Advocate's Digital Diary**  
  A dedicated calendar and diary system for lawyers to log daily matters, track case progress, visualize their schedule, and receive pop-up notifications.

- **📝 Automated Legal Drafting**  
  Create, format, manage, and save formal legal drafts efficiently in a centralized workspace.

- **🔐 Secure, Role-Based Access**  
  JWT-secured, stateless authentication with tailored, isolated dashboards explicitly designed for the unique needs of **Judges** and **Lawyers**.

---

## 🛠️ Technology Stack

| Category | Technologies |
| :--- | :--- |
| **Frontend** | React.js, React Router, Tailwind CSS |
| **Backend Core** | Node.js, Express.js, JWT, Bcrypt |
| **Database** | MongoDB Atlas, Mongoose ODM |
| **AI & NLP** | Python, FastAPI, LangChain, FAISS, Huggingface (InLegalBERT), TogetherAI |
| **Blockchain** | Ethers.js, NFT.storage, IPFS (For immutable document collaboration) |

---

## 📂 Project Architecture

```text
lex-ai/
├── legailybackend/     # 🟢 Node.js API Server (Auth, User Data, DB connection)
├── legaily-doc-ai/     # 🧠 Python AI Microservices (RAG, Summarization, Translation)
├── legalchain/         # 🔗 Smart Contracts & Blockchain integrations
├── src/                # ⚛️ React Frontend UI Components & Pages
├── public/             # 🌐 Static web assets
└── package.json        # 📦 Frontend dependencies & scripts
