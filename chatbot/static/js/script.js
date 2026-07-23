document.addEventListener("DOMContentLoaded", () => {
    // Elements
    const chatInput = document.getElementById("chat-input");
    const sendBtn = document.getElementById("send-btn");
    const messageFeed = document.getElementById("message-feed");
    const welcomeScreen = document.getElementById("welcome-screen");
    const newChatBtn = document.getElementById("new-chat-btn");
    const historyList = document.getElementById("history-list");
    const uploadZone = document.getElementById("upload-zone");
    const fileInput = document.getElementById("file-input");
    
    // Status Indicators
    const modelStatusText = document.getElementById("model-status-text");
    const modelIndicator = document.getElementById("model-indicator");
    const documentCountText = document.getElementById("document-count-text");
    const indexIndicator = document.getElementById("index-indicator");
    const activeDocList = document.getElementById("active-doc-list");
    
    // Application State
    let currentSessionId = localStorage.getItem("current_session_id") || "";
    let isGenerating = false;

    // Initialize Markdown parser configurations
    marked.setOptions({
        breaks: true,
        gfm: true
    });

    // Auto-resize input textbox, char counter, and send button state
    chatInput.addEventListener("input", function() {
        this.style.height = "32px";
        this.style.height = (this.scrollHeight) + "px";
        
        const charCount = this.value.length;
        document.getElementById("char-counter").textContent = `${charCount} character${charCount !== 1 ? 's' : ''}`;
        
        if (this.value.trim().length > 0 && !isGenerating) {
            sendBtn.removeAttribute("disabled");
        } else {
            sendBtn.setAttribute("disabled", "true");
        }
    });

    // Handle Enter and Shift+Enter keypress
    chatInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            submitMessage();
        }
    });

    sendBtn.addEventListener("click", submitMessage);
    newChatBtn.addEventListener("click", startNewChat);
    
    // Bottom actions bar bindings
    document.getElementById("attach-btn").addEventListener("click", () => fileInput.click());
    document.getElementById("clear-chat-btn").addEventListener("click", startNewChat);

    // Initialize application
    init();

    function init() {
        fetchStatus();
        fetchHistory();
        
        if (currentSessionId) {
            loadSession(currentSessionId);
        } else {
            showWelcomeScreen();
        }
        
        // Setup status poll every 8 seconds to check model load status
        setInterval(fetchStatus, 8000);
    }

    // Load overall server status (model load, index size, indexed PDFs)
    async function fetchStatus() {
        try {
            const res = await fetch("/status");
            if (!res.ok) throw new Error("Status check failed");
            const data = await res.json();
            
            // Model Status Update
            modelStatusText.textContent = data.model_status;
            modelIndicator.className = "status-indicator";
            
            if (data.model_status === "Loaded") {
                modelIndicator.classList.add("green");
                modelStatusText.title = `Running model: ${data.selected_model}`;
            } else if (data.model_status === "Loading") {
                modelIndicator.classList.add("yellow");
            } else if (data.model_status === "Failed") {
                modelIndicator.classList.add("red");
                modelStatusText.title = data.model_error;
            } else {
                modelIndicator.classList.add("red");
            }

            // Documents Status Update
            documentCountText.textContent = `${data.documents_count} Document${data.documents_count !== 1 ? 's' : ''}`;
            indexIndicator.className = "status-indicator";
            if (data.has_index) {
                indexIndicator.classList.add("green");
            } else {
                indexIndicator.classList.add("red");
            }
            
            // Build documents list tooltip
            if (data.documents && data.documents.length > 0) {
                const docNames = data.documents.map(d => d.filename).join(", ");
                activeDocList.textContent = docNames;
                activeDocList.title = docNames;
            } else {
                activeDocList.textContent = "None";
            }
        } catch (err) {
            console.error("Error fetching system status:", err);
        }
    }

    // Load historical sessions to populate the sidebar
    async function fetchHistory() {
        try {
            const res = await fetch("/history");
            if (!res.ok) throw new Error("History check failed");
            const data = await res.json();
            
            historyList.innerHTML = "";
            if (data.sessions && data.sessions.length > 0) {
                data.sessions.forEach(session => {
                    const item = document.createElement("div");
                    item.className = "history-item";
                    if (session.session_id === currentSessionId) {
                        item.classList.add("active");
                    }
                    item.dataset.id = session.session_id;
                    
                    item.innerHTML = `
                        <div class="history-label">
                            <span class="history-icon">💬</span>
                            <span>${escapeHtml(session.title || "Conversation")}</span>
                        </div>
                        <button class="history-delete-btn" title="Delete conversation">🗑️</button>
                    `;
                    
                    // Click history item
                    item.addEventListener("click", (e) => {
                        if (e.target.classList.contains("history-delete-btn")) {
                            e.stopPropagation();
                            deleteSession(session.session_id);
                        } else {
                            loadSession(session.session_id);
                        }
                    });
                    
                    historyList.appendChild(item);
                });
            } else {
                historyList.innerHTML = `<div style="text-align:center; padding:20px; font-size:13px; color:var(--text-muted);">No chat history</div>`;
            }
        } catch (err) {
            console.error("Failed to load history list:", err);
        }
    }

    // Delete a chat session
    async function deleteSession(sessionId) {
        if (!confirm("Are you sure you want to delete this conversation?")) return;
        
        try {
            const res = await fetch(`/history/${sessionId}`, { method: "DELETE" });
            if (!res.ok) throw new Error("Failed to delete session");
            
            showNotification("Conversation deleted", "success");
            
            if (currentSessionId === sessionId) {
                startNewChat();
            }
            fetchHistory();
        } catch (err) {
            showNotification("Failed to delete session", "error");
            console.error(err);
        }
    }

    // Reset Chat State
    function startNewChat() {
        currentSessionId = "";
        localStorage.removeItem("current_session_id");
        chatInput.value = "";
        chatInput.style.height = "32px";
        document.getElementById("char-counter").textContent = "0 characters";
        sendBtn.setAttribute("disabled", "true");
        
        document.querySelectorAll(".history-item").forEach(item => item.classList.remove("active"));
        showWelcomeScreen();
        messageFeed.innerHTML = "";
    }

    // Display welcome dashboard when clean
    function showWelcomeScreen() {
        welcomeScreen.style.display = "flex";
        messageFeed.style.display = "none";
    }

    // Hide welcome dashboard and show message box
    function hideWelcomeScreen() {
        welcomeScreen.style.display = "none";
        messageFeed.style.display = "flex";
    }

    // Load active session chats from server
    async function loadSession(sessionId) {
        currentSessionId = sessionId;
        localStorage.setItem("current_session_id", sessionId);
        
        // Highlight active sidebar item
        document.querySelectorAll(".history-item").forEach(item => {
            if (item.dataset.id === sessionId) {
                item.classList.add("active");
            } else {
                item.classList.remove("active");
            }
        });
        
        try {
            const res = await fetch(`/history/${sessionId}`);
            if (!res.ok) throw new Error("Failed to load chat history");
            const data = await res.json();
            
            messageFeed.innerHTML = "";
            hideWelcomeScreen();
            
            if (data.chats && data.chats.length > 0) {
                data.chats.forEach(chat => {
                    appendMessage("user", chat.question);
                    appendMessage("bot", chat.answer);
                });
                scrollChatToBottom();
            }
        } catch (err) {
            showNotification("Error loading history", "error");
            console.error(err);
        }
    }

    // Submit user message
    async function submitMessage() {
        const text = chatInput.value.trim();
        if (!text || isGenerating) return;
        
        isGenerating = true;
        chatInput.value = "";
        chatInput.style.height = "32px";
        document.getElementById("char-counter").textContent = "0 characters";
        sendBtn.setAttribute("disabled", "true");
        chatInput.blur();
        
        hideWelcomeScreen();
        
        // 1. Add User bubble
        appendMessage("user", text);
        scrollChatToBottom();
        
        // 2. Create Bot placeholder with status and thinking animation
        const botMessageRow = document.createElement("div");
        botMessageRow.className = "message-row bot";
        
        botMessageRow.innerHTML = `
            <div class="message-avatar">🤖</div>
            <div class="message-content-wrapper">
                <div class="message-bubble">
                    <div class="typing-indicator" id="typing-indicator">
                        <div class="typing-dot"></div>
                        <div class="typing-dot"></div>
                        <div class="typing-dot"></div>
                    </div>
                    <div class="bot-status-text" style="font-size:12px; color:var(--text-muted); margin-bottom:4px; font-style:italic;">Initializing...</div>
                    <div class="bot-text" style="display:none;"></div>
                </div>
                <div class="message-meta" style="display:none;">
                    <span class="response-time">⏱️ 0.0s</span>
                </div>
            </div>
        `;
        
        messageFeed.appendChild(botMessageRow);
        scrollChatToBottom();
        
        const statusText = botMessageRow.querySelector(".bot-status-text");
        const botTextContainer = botMessageRow.querySelector(".bot-text");
        const typingIndicator = botMessageRow.querySelector("#typing-indicator");
        const metaContainer = botMessageRow.querySelector(".message-meta");
        const timeBadge = botMessageRow.querySelector(".response-time");
        
        let answerAccumulator = "";
        
        try {
            // Initiate fetch stream
            const response = await fetch("/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    message: text,
                    session_id: currentSessionId
                })
            });
            
            if (!response.ok) {
                throw new Error(`HTTP Error ${response.status}`);
            }
            
            const reader = response.body.getReader();
            const decoder = new TextDecoder("utf-8");
            let buffer = "";
            
            while (true) {
                const { value, done } = await reader.read();
                if (done) break;
                
                buffer += decoder.decode(value, { stream: true });
                const parts = buffer.split("\n\n");
                
                // Retain incomplete last item in buffer
                buffer = parts.pop();
                
                for (const part of parts) {
                    const line = part.trim();
                    if (line.startsWith("data: ")) {
                        const jsonStr = line.substring(6);
                        try {
                            const payload = JSON.parse(jsonStr);
                            
                            if (payload.type === "session_id") {
                                // Save session ID
                                if (!currentSessionId) {
                                    currentSessionId = payload.content;
                                    localStorage.setItem("current_session_id", currentSessionId);
                                    fetchHistory();
                                }
                            } else if (payload.type === "status") {
                                // Update status indicator
                                statusText.style.display = "block";
                                statusText.textContent = payload.content;
                            } else if (payload.type === "token") {
                                // Stream tokens
                                if (typingIndicator) {
                                    typingIndicator.remove();
                                }
                                statusText.style.display = "none";
                                botTextContainer.style.display = "block";
                                
                                answerAccumulator += payload.content;
                                botTextContainer.innerHTML = formatMarkdown(answerAccumulator);
                                Prism.highlightAllUnder(botTextContainer);
                                scrollChatToBottom();
                            } else if (payload.type === "meta") {
                                // Metadata completion
                                metaContainer.style.display = "flex";
                                timeBadge.textContent = `⏱️ ${payload.elapsed_time}s`;
                                
                                // Source citation list
                                if (payload.sources && payload.sources.length > 0) {
                                    const citationBox = document.createElement("div");
                                    citationBox.className = "citation-container";
                                    citationBox.innerHTML = `
                                        <div class="citation-header">Source Citations</div>
                                        <div class="citation-list">
                                            ${payload.sources.map(src => `<span class="citation-chip">${escapeHtml(src)}</span>`).join("")}
                                        </div>
                                    `;
                                    botMessageRow.querySelector(".message-content-wrapper").appendChild(citationBox);
                                }
                                scrollChatToBottom();
                            } else if (payload.type === "error") {
                                throw new Error(payload.content);
                            }
                        } catch (err) {
                            console.error("JSON parse error on SSE stream chunk:", err, line);
                        }
                    }
                }
            }
        } catch (err) {
            console.error("Stream reader exception:", err);
            if (typingIndicator) typingIndicator.remove();
            statusText.style.display = "none";
            botTextContainer.style.display = "block";
            botTextContainer.innerHTML = `<span style="color:#ef4444;">❌ System Error: ${escapeHtml(err.message)}</span>`;
            scrollChatToBottom();
        } finally {
            isGenerating = false;
            fetchHistory(); // Refresh session titles in case of new conversation
        }
    }

    // Append static message bubbles (for historical chats load)
    function appendMessage(role, text) {
        const row = document.createElement("div");
        row.className = `message-row ${role}`;
        
        const avatar = role === "user" ? "👤" : "🤖";
        
        row.innerHTML = `
            <div class="message-avatar">${avatar}</div>
            <div class="message-content-wrapper">
                <div class="message-bubble">
                    <div class="${role}-text">${role === "user" ? escapeHtml(text) : formatMarkdown(text)}</div>
                </div>
            </div>
        `;
        
        messageFeed.appendChild(row);
        if (role === "bot") {
            Prism.highlightAllUnder(row);
        }
    }

    // Scroll active chat view to bottom
    function scrollChatToBottom() {
        messageFeed.scrollTop = messageFeed.scrollHeight;
    }

    // Format markdown text and structure code block wrappers with copy buttons
    function formatMarkdown(markdownText) {
        const rawHtml = marked.parse(markdownText);
        
        const tempDiv = document.createElement("div");
        tempDiv.innerHTML = rawHtml;
        
        // Wrap syntax-highlighted code tags inside copy-capable wrappers
        const preBlocks = tempDiv.querySelectorAll("pre");
        preBlocks.forEach(pre => {
            const code = pre.querySelector("code");
            if (code) {
                let language = "code";
                const classList = code.className.split(" ");
                for (const cls of classList) {
                    if (cls.startsWith("language-")) {
                        language = cls.replace("language-", "");
                        break;
                    }
                }
                
                const container = document.createElement("div");
                container.className = "code-container";
                container.innerHTML = `
                    <div class="code-header">
                        <span>${language.toUpperCase()}</span>
                        <button class="copy-code-btn" onclick="copyToClipboard(this)">Copy</button>
                    </div>
                `;
                
                pre.parentNode.insertBefore(container, pre);
                container.appendChild(pre);
            }
        });
        
        return tempDiv.innerHTML;
    }

    // HTML escape utility
    function escapeHtml(unsafe) {
        return unsafe
             .replace(/&/g, "&amp;")
             .replace(/</g, "&lt;")
             .replace(/>/g, "&gt;")
             .replace(/"/g, "&quot;")
             .replace(/'/g, "&#039;");
    }

    // Display floating toast alerts
    function showNotification(message, type = "success") {
        const toast = document.createElement("div");
        toast.style.position = "fixed";
        toast.style.bottom = "24px";
        toast.style.right = "24px";
        toast.style.padding = "14px 20px";
        toast.style.borderRadius = "12px";
        toast.style.color = "white";
        toast.style.zIndex = "1000";
        toast.style.boxShadow = "0 8px 32px rgba(0,0,0,0.18)";
        toast.style.fontSize = "14px";
        toast.style.fontWeight = "600";
        toast.style.fontFamily = "var(--font-body)";
        toast.style.transition = "all 0.35s cubic-bezier(0.16, 1, 0.3, 1)";
        toast.style.transform = "translateY(20px)";
        toast.style.opacity = "0";
        toast.style.backdropFilter = "blur(12px)";
        toast.style.border = "1px solid rgba(255,255,255,0.08)";
        
        if (type === "success") {
            toast.style.background = "linear-gradient(135deg, rgba(16, 185, 129, 0.8) 0%, rgba(5, 150, 105, 0.85) 100%)";
        } else {
            toast.style.background = "linear-gradient(135deg, rgba(239, 68, 68, 0.8) 0%, rgba(220, 38, 38, 0.85) 100%)";
        }
        
        toast.textContent = message;
        document.body.appendChild(toast);
        
        setTimeout(() => {
            toast.style.transform = "translateY(0)";
            toast.style.opacity = "1";
        }, 10);
        
        setTimeout(() => {
            toast.style.transform = "translateY(20px)";
            toast.style.opacity = "0";
            setTimeout(() => toast.remove(), 350);
        }, 4000);
    }

    // Drag-and-Drop file uploads
    uploadZone.addEventListener("click", () => fileInput.click());
    
    uploadZone.addEventListener("dragover", (e) => {
        e.preventDefault();
        uploadZone.classList.add("dragover");
    });
    
    uploadZone.addEventListener("dragleave", () => {
        uploadZone.classList.remove("dragover");
    });
    
    uploadZone.addEventListener("drop", (e) => {
        e.preventDefault();
        uploadZone.classList.remove("dragover");
        
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handleFileUpload(files[0]);
        }
    });

    fileInput.addEventListener("change", (e) => {
        if (e.target.files.length > 0) {
            handleFileUpload(e.target.files[0]);
        }
    });

    function handleFileUpload(file) {
        if (!file.name.toLowerCase().endswith(".pdf")) {
            showNotification("Only PDF files are supported.", "error");
            return;
        }
        
        const formData = new FormData();
        formData.append("file", file);
        
        const xhr = new XMLHttpRequest();
        const progressFill = uploadZone.querySelector(".upload-progress-fill");
        const progressBar = uploadZone.querySelector(".upload-progress-bar");
        const uploadIcon = uploadZone.querySelector(".upload-icon");
        
        progressBar.style.display = "block";
        progressFill.style.width = "0%";
        uploadIcon.textContent = "⏳";
        
        xhr.upload.addEventListener("progress", (e) => {
            if (e.lengthComputable) {
                const percent = Math.round((e.loaded / e.total) * 100);
                progressFill.style.width = percent + "%";
            }
        });
        
        xhr.addEventListener("load", () => {
            progressBar.style.display = "none";
            uploadIcon.textContent = "📤";
            fileInput.value = ""; // clear file selection
            
            if (xhr.status === 200) {
                const res = JSON.parse(xhr.responseText);
                showNotification(res.message || "File uploaded successfully!", "success");
                fetchStatus(); // refresh status UI (number of documents)
            } else {
                let errMsg = "Upload failed.";
                try {
                    const res = JSON.parse(xhr.responseText);
                    errMsg = res.error || errMsg;
                } catch(e){}
                showNotification(errMsg, "error");
            }
        });
        
        xhr.addEventListener("error", () => {
            progressBar.style.display = "none";
            uploadIcon.textContent = "📤";
            fileInput.value = "";
            showNotification("Network error occurred.", "error");
        });
        
        xhr.open("POST", "/upload");
        xhr.send(formData);
    }
});

// Copy Code Block Handler (globally scoped)
window.copyToClipboard = function(button) {
    const container = button.closest(".code-container");
    const codeEl = container.querySelector("code");
    if (codeEl) {
        const text = codeEl.textContent;
        navigator.clipboard.writeText(text).then(() => {
            button.textContent = "Copied!";
            button.style.color = "#10b981";
            setTimeout(() => {
                button.textContent = "Copy";
                button.style.color = "";
            }, 2000);
        }).catch((err) => {
            console.error("Clipboard copy failed:", err);
            button.textContent = "Error";
            setTimeout(() => {
                button.textContent = "Copy";
            }, 2000);
        });
    }
};

// Polyfill for endswith (case-insensitive or simple check)
if (!String.prototype.endswith) {
    String.prototype.endswith = function(suffix) {
        return this.indexOf(suffix, this.length - suffix.length) !== -1;
    };
}
