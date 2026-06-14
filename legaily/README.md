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
```

---

## 🚀 Getting Started

Follow these steps to get a local development environment up and running.

### 1. Backend Setup (Node.js)
Navigate to the backend directory, install dependencies, and start the server:
```bash
cd legailybackend
npm install
npm start
```
**Environment Variables:** Create a `.env` file in the `legailybackend/` directory with your secrets:
```env
MONGO_URI=your_mongodb_atlas_connection_string
JWT_SECRET=your_super_secret_jwt_key
COHERE_API_KEY=your_cohere_api_key
```

### 2. AI Services Setup (Python/FastAPI)
Navigate to the Doc AI server directory, install the Python packages, and run the service:
```bash
cd legaily-doc-ai/server
pip install -r requirements.txt
python run.py
```

### 3. Frontend Setup (React)
Open a new terminal at the root of the project, install the React dependencies, and launch the client app:
```bash
npm install
npm start
```
*The web application will open automatically at `http://localhost:3000`.*

---

## 💡 Contributions
This platform was built collaboratively as part of an academic project focusing on:
- **Full-Stack Development:** Scalable infrastructure, routing, and role-based access.
- **AI Integration:** Advanced retrieval-augmented generation (RAG) and document parsing.
- **UI/UX Design:** Clean, highly responsive front-end interfaces tailored for legal professionals.

---

## 🤝 Acknowledgments
- **Huggingface** for the InLegalBERT model.
- **LangChain & FAISS** for powering the semantic search architecture.
- **TogetherAI & OpenAI** for LLM support.
- The open-source community for making modern legal tech possible.
