import { useEffect, useRef, useState } from "react";
import {
  ArrowRight, Bot, Check, ChevronRight, FileText, FolderKanban,
  LoaderCircle, LogOut, MessageSquare, Paperclip, Plus, Send, Sparkles, X,
} from "lucide-react";
import "./index.css";

async function api(path, options = {}) {
  const response = await fetch(path, { credentials: "same-origin", ...options });
  const contentType = response.headers.get("content-type") || "";
  let data = null;
  if (contentType.includes("application/json")) data = await response.json();
  else if (!response.ok) data = await response.text();
  if (!response.ok) {
    let message = "Something went wrong. Please try again.";
    if (typeof data?.detail === "string") message = data.detail;
    else if (Array.isArray(data?.detail)) message = data.detail.map((item) => item.msg).join(", ");
    else if (typeof data === "string" && data) message = data;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return data;
}

function jsonRequest(method, body) {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

function Logo({ light = false }) {
  return (
    <div className={`brand ${light ? "brand-light" : ""}`}>
      <div className="brand-mark"><Sparkles size={19} strokeWidth={2.2} /></div>
      <div><div className="brand-name">ManagerPilot</div><div className="brand-caption">YOUR DELIVERY WORKSPACE</div></div>
    </div>
  );
}

function Notice({ message, onClose }) {
  if (!message) return null;
  return (
    <div className="notice" role="alert">
      <span>{message}</span>
      <button type="button" className="icon-button" onClick={onClose} aria-label="Dismiss notification"><X size={16} /></button>
    </div>
  );
}

function AuthScreen({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const isRegistering = mode === "register";

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (isRegistering) await api("/api/auth/register", jsonRequest("POST", { name, email, password }));
      const result = await api("/api/auth/login", jsonRequest("POST", { email, password }));
      onAuthenticated(result.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-layout">
      <section className="auth-story">
        <Logo light />
        <div className="story-content">
          <div className="eyebrow light-eyebrow">A CALMER WAY TO DELIVER</div>
          <h1>Bring clarity to the work that matters.</h1>
          <p>Organize your projects, explore requirements, and keep important conversations in one focused workspace.</p>
          <div className="story-card">
            <div className="story-card-icon"><Sparkles size={20} /></div>
            <div><strong>From ambiguity to alignment</strong><span>Give your project a thoughtful starting point.</span></div>
          </div>
        </div>
        <div className="story-footer">Built for thoughtful project delivery.</div>
      </section>
      <section className="auth-panel">
        <div className="auth-form-wrap">
          <div className="mobile-brand"><Logo /></div>
          <div className="eyebrow">WELCOME TO MANAGERPILOT</div>
          <h2>{isRegistering ? "Create your account" : "Welcome back"}</h2>
          <p className="muted auth-description">{isRegistering ? "Set up your workspace to get started." : "Sign in to continue to your workspace."}</p>
          <Notice message={error} onClose={() => setError("")} />
          <form className="auth-form" onSubmit={handleSubmit}>
            {isRegistering && <label>Full name<input autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" maxLength={200} required /></label>}
            <label>Email address<input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" required /></label>
            <label>Password<input type="password" autoComplete={isRegistering ? "new-password" : "current-password"} value={password} onChange={(e) => setPassword(e.target.value)} placeholder={isRegistering ? "At least 8 characters" : "Your password"} minLength={isRegistering ? 8 : 1} maxLength={128} required /></label>
            <button className="primary-button auth-submit" disabled={busy}>
              {busy ? <><LoaderCircle className="spinner" size={18} />Please wait</> : <>{isRegistering ? "Create account" : "Sign in"}<ArrowRight size={18} /></>}
            </button>
          </form>
          <p className="auth-switch">{isRegistering ? "Already have an account?" : "New to ManagerPilot?"}{" "}
            <button type="button" className="text-button" onClick={() => { setError(""); setMode(isRegistering ? "login" : "register"); }}>
              {isRegistering ? "Sign in" : "Create an account"}
            </button>
          </p>
        </div>
      </section>
    </main>
  );
}

function Message({ message }) {
  const isAssistant = message.role === "assistant";
  return (
    <article className={`message ${isAssistant ? "message-assistant" : "message-user"}`}>
      <div className={`message-avatar ${isAssistant ? "assistant-avatar" : "user-avatar"}`}>{isAssistant ? <Sparkles size={16} /> : "Y"}</div>
      <div className="message-body">
        <div className="message-meta"><strong>{isAssistant ? "ManagerPilot" : "You"}</strong><span>{isAssistant ? "ASSISTANT" : "PROJECT MEMBER"}</span></div>
        {message.content && <div className="message-text">{message.content}</div>}
        {message.attachments?.length > 0 && <div className="attachment-list">{message.attachments.map((attachment) => (
          <a className="attachment" href={`/api/attachments/${encodeURIComponent(attachment.id)}`} key={attachment.id} download>
            <FileText size={17} /><span>{attachment.filename}</span><span className="attachment-action">Download</span>
          </a>
        ))}</div>}
      </div>
    </article>
  );
}

function Workspace({ user, onLogout }) {
  const [projects, setProjects] = useState([]);
  const [projectName, setProjectName] = useState("");
  const [selectedProject, setSelectedProject] = useState(null);
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);
  const [error, setError] = useState("");
  const [warning, setWarning] = useState("");
  const [loadingProjects, setLoadingProjects] = useState(true);
  const [openingProject, setOpeningProject] = useState(false);
  const [creatingProject, setCreatingProject] = useState(false);
  const [sending, setSending] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [finalizing, setFinalizing] = useState(false);
  const [reviewNote, setReviewNote] = useState("");
  const [sendStage, setSendStage] = useState("");
  const fileInput = useRef(null);
  const chatScroll = useRef(null);
  const busy = openingProject || sending || generating || finalizing || creatingProject;

  async function loadProjects() {
    setLoadingProjects(true);
    try { setProjects(await api("/api/projects")); }
    catch (err) { setError(err.message); }
    finally { setLoadingProjects(false); }
  }

  useEffect(() => { loadProjects(); }, []);
  useEffect(() => {
    if (chatScroll.current) chatScroll.current.scrollTop = chatScroll.current.scrollHeight;
  }, [messages, sending, generating, sendStage]);

  async function openProject(project) {
    if (selectedProject && selectedProject.id !== project.id && (draft.trim() || selectedFile)) {
      if (!window.confirm("Discard your unsent message and attachment?")) return;
    }
    setError(""); setWarning(""); setReviewNote(""); setDraft(""); setSelectedFile(null);
    setOpeningProject(true); setSelectedProject(project); setConversationId(null); setMessages([]);
    try {
      const conversation = await api(`/api/projects/${encodeURIComponent(project.id)}/conversations`, jsonRequest("POST", { feature: "requirements" }));
      const history = await api(`/api/conversations/${encodeURIComponent(conversation.id)}/messages`);
      setConversationId(conversation.id); setMessages(history);
    } catch (err) { setError(err.message); }
    finally { setOpeningProject(false); }
  }

  async function createProject(event) {
    event.preventDefault();
    const name = projectName.trim();
    if (!name) return;
    setCreatingProject(true); setError("");
    try {
      const project = await api("/api/projects", jsonRequest("POST", { name }));
      setProjects((current) => [...current, project]); setProjectName("");
      await openProject(project);
    } catch (err) { setError(err.message); }
    finally { setCreatingProject(false); }
  }

  function chooseFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !conversationId || busy) return;
    if (!file.name.toLowerCase().endsWith(".txt")) { setError("Please choose a TXT file."); return; }
    if (file.size > 1_000_000) { setError("Please choose a file no larger than 1 MB."); return; }
    setError(""); setSelectedFile(file);
  }

  async function sendMessage(event) {
    event.preventDefault();
    const content = draft.trim();
    const file = selectedFile;
    if ((!content && !file) || !conversationId || busy) return;
    setSending(true); setError(""); setWarning(""); setReviewNote("");
    let uploadSaved = false;
    let chatSucceeded = false;
    try {
      let requestBody;
      if (file) {
        setSendStage("Uploading document…");
        const form = new FormData();
        form.append("file", file);
        form.append("content", content);
        const uploaded = await api(`/api/conversations/${encodeURIComponent(conversationId)}/attachments`, { method: "POST", body: form });
        uploadSaved = true;
        setDraft(""); setSelectedFile(null);
        setMessages((current) => [...current, {
          id: uploaded.message_id, role: "user", content: uploaded.content,
          attachments: [uploaded.attachment],
        }]);
        requestBody = { uploaded_message_id: uploaded.message_id };
      } else {
        requestBody = { content };
      }
      setSendStage("ManagerPilot is thinking…");
      const result = await api(`/api/conversations/${encodeURIComponent(conversationId)}/chat`, jsonRequest("POST", requestBody));
      chatSucceeded = true;
      if (!file) setDraft("");
      if (result?.document_warnings?.length) setWarning(result.document_warnings.join(" "));
      const history = await api(`/api/conversations/${encodeURIComponent(conversationId)}/messages`);
      setMessages(history);
    } catch (err) {
      if (chatSucceeded) {
        setError("The reply was saved, but the chat could not be refreshed. Reopen this project to see it.");
      } else if (uploadSaved) {
        setError(`Your document and message were saved, but the assistant could not respond: ${err.message} Send another message to continue; you don't need to upload the file again.`);
      } else {
        setError(`${err.message} Check the chat before retrying; the request may have been received.`);
      }
    } finally { setSending(false); setSendStage(""); }
  }

  async function createQuestionDocuments() {
    if (!conversationId || busy || messages.length === 0) return;
    if ((draft.trim() || selectedFile) && !window.confirm("Your unsent message or file will not be included. Generate using only sent messages?")) return;
    setGenerating(true);
    setError("");
    setWarning("");
    setReviewNote("");
    let generated = false;
    try {
      const result = await api(
        `/api/conversations/${encodeURIComponent(conversationId)}/question-documents`,
        { method: "POST" },
      );
      generated = true;
      if (result?.document_warnings?.length) setWarning(result.document_warnings.join(" "));
      if (result?.status === "no_unresolved_questions") {
        setReviewNote("No important unresolved questions were found. Review the conversation, then finalize the requirements if they look complete.");
      } else if (result?.status === "no_new_questions") {
        const repeatedCount = Number(result?.skipped_repeats || 0);
        const repeatedDetail = repeatedCount > 0
          ? `${repeatedCount} earlier question${repeatedCount === 1 ? " was" : "s were"} excluded as repeats. `
          : "";
        setReviewNote(`No new question documents were created. ${repeatedDetail}Earlier questions may still be unresolved; review previous question documents and the Open items in the final summary.`);
      } else if (result?.skipped_repeats > 0) {
        setReviewNote(`Question documents created. ${result.skipped_repeats} repeated question${result.skipped_repeats === 1 ? " was" : "s were"} left out.`);
      }
      const history = await api(`/api/conversations/${encodeURIComponent(conversationId)}/messages`);
      setMessages(history);
    } catch (err) {
      setError(generated
        ? "The documents were saved, but the chat could not refresh. Reopen this project to see them."
        : `${err.message} Check the chat before retrying; the documents may have been created.`);
    } finally {
      setGenerating(false);
    }
  }

  async function finalizeRequirements() {
    if (!conversationId || busy || messages.length === 0) return;
    if ((draft.trim() || selectedFile) && !window.confirm("Your unsent message or file will not be included. Finalize using only sent messages?")) return;
    setFinalizing(true);
    setError("");
    setWarning("");
    setReviewNote("");
    let saved = false;
    try {
      const result = await api(
        `/api/conversations/${encodeURIComponent(conversationId)}/requirements/finalize`,
        { method: "POST" },
      );
      saved = true;
      if (result?.document_warnings?.length) setWarning(result.document_warnings.join(" "));
      setReviewNote("Final summary saved. You can keep chatting and click Finalize again to save a newer snapshot.");
      const history = await api(`/api/conversations/${encodeURIComponent(conversationId)}/messages`);
      setMessages(history);
    } catch (err) {
      setError(saved
        ? "The summary was saved, but the chat could not refresh. Reopen this project to see it."
        : `${err.message} Check the chat before retrying; the summary may have been saved.`);
    } finally {
      setFinalizing(false);
    }
  }

  async function handleLogout() {
    setError("");
    try { await api("/api/auth/logout", { method: "POST" }); onLogout(); }
    catch (err) { setError(err.message); }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Logo />
        <div className="sidebar-section">
          <div className="sidebar-heading"><span>WORKSPACE</span><FolderKanban size={15} /></div>
          <div className="nav-active"><FolderKanban size={17} />Projects</div>
        </div>
        <div className="sidebar-section project-section">
          <div className="sidebar-heading"><span>YOUR PROJECTS</span><span className="project-count">{projects.length}</span></div>
          <form className="project-form" onSubmit={createProject}>
            <label className="sr-only" htmlFor="new-project">New project name</label>
            <input id="new-project" value={projectName} onChange={(e) => setProjectName(e.target.value)} placeholder="New project name" maxLength={200} />
            <button type="submit" aria-label="Create project" disabled={busy || !projectName.trim()}><Plus size={18} /></button>
          </form>
          <div className="project-list">
            {loadingProjects && <p className="sidebar-note">Loading projects…</p>}
            {!loadingProjects && projects.length === 0 && <p className="sidebar-note">Create your first project above.</p>}
            {projects.map((project) => (
              <button type="button" key={project.id} disabled={busy} className={`project-item ${selectedProject?.id === project.id ? "project-selected" : ""}`} onClick={() => openProject(project)} title={project.name}>
                <span className="project-dot" /><span className="project-label">{project.name}</span><ChevronRight size={15} />
              </button>
            ))}
          </div>
        </div>
        <div className="sidebar-footer">
          <div className="profile-avatar">{user.name?.charAt(0).toUpperCase() || "U"}</div>
          <div className="profile-details"><strong>{user.name}</strong><span>{user.email}</span></div>
          <span className="tooltip-wrap">
            <button type="button" className="icon-button logout-button" onClick={handleLogout} disabled={busy} aria-label="Log out" aria-describedby="logout-tip"><LogOut size={17} /></button>
            <span className="tooltip" id="logout-tip" role="tooltip">Logout</span>
          </span>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><ChevronRight size={15} /><strong>{selectedProject?.name || "Projects"}</strong></div>
          <span className="workspace-badge"><span /> YOUR WORKSPACE</span>
        </header>
        <div className="workspace-content">
          <Notice message={error} onClose={() => setError("")} />
          {!selectedProject ? (
            <section className="welcome-view">
              <div className="welcome-icon"><Sparkles size={25} /></div>
              <div className="eyebrow">YOUR PROJECT WORKSPACE</div>
              <h1>Good work starts with clarity.</h1>
              <p>Select a project from the sidebar, or create a new one to start exploring its requirements.</p>
              <div className="welcome-steps"><div><span>01</span> Create a project</div><ChevronRight size={16} /><div><span>02</span> Add requirements</div><ChevronRight size={16} /><div><span>03</span> Start a conversation</div></div>
            </section>
          ) : (
            <>
              <div className="page-heading"><div><div className="eyebrow">PROJECT WORKSPACE</div><h1 title={selectedProject.name}>{selectedProject.name}</h1><p>Turn early requirements into clearer decisions.</p></div><div className="project-status"><Check size={14} /> Active project</div></div>
              <div className="feature-tabs"><div className="feature-tab active-tab"><MessageSquare size={16} />Requirements</div><div className="feature-tab unavailable-tab"><FolderKanban size={16} />Planning<span>Coming soon</span></div></div>
              <section className="chat-card" aria-label="Requirements conversation">
                <div className="chat-header"><div className="chat-header-icon"><Sparkles size={19} /></div><div><h2>Requirements assistant</h2><p>Explore gaps and clarify what your project needs.</p></div><div className="chat-actions"><button type="button" className="generate-button" onClick={createQuestionDocuments} disabled={!conversationId || busy || messages.length === 0} title="Create question drafts for any unresolved client or EM gaps">{generating ? <LoaderCircle className="spinner" size={15} /> : <FileText size={15} />} Create questions</button><button type="button" className="finalize-button" onClick={finalizeRequirements} disabled={!conversationId || busy || messages.length === 0} title="Save a requirements snapshot. This does not close or lock the conversation.">{finalizing ? <LoaderCircle className="spinner" size={15} /> : <Check size={15} />} Finalize</button></div></div>
                <div className="chat-scroll" ref={chatScroll}>
                  {openingProject ? <div className="loading-state"><LoaderCircle className="spinner" size={22} />Opening conversation…</div>
                    : messages.length === 0 && conversationId && !sending && !generating ? <div className="empty-chat"><div className="empty-chat-icon"><Bot size={24} /></div><h3>Let’s understand your project.</h3><p>Add a TXT document and an optional message, then press send.</p><div className="suggestion">“What are the most important gaps in these requirements?”</div></div>
                    : <div className="messages">{messages.map((message) => <Message key={message.id} message={message} />)}{(sending || generating || finalizing) && <div className="thinking" role="status"><LoaderCircle className="spinner" size={16} />{finalizing ? "Saving final summary…" : generating ? "Creating question documents…" : sendStage || "Sending…"}</div>}</div>}
                </div>
                <div className="composer-area">
                  {warning && <div className="warning" role="status">{warning}</div>}
                  {reviewNote && <div className="review-note" role="status">{reviewNote}</div>}
                  <form className="composer-wrapper" onSubmit={sendMessage}>
                    {selectedFile && <div className="file-preview"><FileText size={17} /><div className="file-preview-details"><strong>{selectedFile.name}</strong><span>Ready to send · {(selectedFile.size / 1024).toFixed(1)} KB</span></div><button type="button" className="icon-button" onClick={() => setSelectedFile(null)} disabled={busy} aria-label={`Remove ${selectedFile.name}`}><X size={16} /></button></div>}
                    <div className="composer">
                      <input ref={fileInput} className="sr-only" type="file" accept=".txt,text/plain" onChange={chooseFile} aria-label="Choose a TXT requirements file" />
                      <button type="button" className="attach-button" onClick={() => fileInput.current?.click()} disabled={!conversationId || busy} aria-label="Attach TXT file" title="Attach TXT file"><Paperclip size={19} /></button>
                      <label className="sr-only" htmlFor="chat-draft">Your message</label>
                      <textarea id="chat-draft" value={draft} onChange={(e) => setDraft(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }} placeholder={selectedFile ? "Add a message (optional)…" : "Ask about your project requirements..."} rows={1} maxLength={10000} disabled={!conversationId || busy} />
                      <button className="send-button" type="submit" disabled={!conversationId || busy || (!draft.trim() && !selectedFile)} aria-label="Send message"><Send size={17} /></button>
                    </div>
                  </form>
                  <div className="composer-caption">TXT files up to 1 MB · AI can make mistakes. Review its answers.</div>
                </div>
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [startupError, setStartupError] = useState("");
  useEffect(() => {
    async function checkSession() {
      try { setUser(await api("/api/auth/me")); }
      catch (err) { if (err.status !== 401) setStartupError("Could not connect to the backend. Check that it is running."); }
      finally { setCheckingSession(false); }
    }
    checkSession();
  }, []);
  if (checkingSession) return <div className="app-loading"><LoaderCircle className="spinner" size={25} /><span>Opening your workspace…</span></div>;
  if (!user) return <>{startupError && <div className="startup-notice" role="alert">{startupError}</div>}<AuthScreen onAuthenticated={setUser} /></>;
  return <Workspace user={user} onLogout={() => setUser(null)} />;
}