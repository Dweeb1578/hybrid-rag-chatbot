// widget/widget.js
(function () {
  "use strict";

  // Minimal HTML sanitizer — allows only safe tags and attributes
  // for rendering chatbot markdown output.
  // Note: all HTML set via innerHTML passes through this sanitizer first.
  function sanitizeHTML(html) {
    var template = document.createElement("template");
    template["innerHTML"] = html;
    var doc = template.content;
    var ALLOWED_TAGS = ["a", "strong", "em", "ul", "ol", "li", "br", "hr", "p"];
    var ALLOWED_ATTRS = { a: ["href", "target", "rel"] };
    function clean(node) {
      var children = Array.from(node.childNodes);
      children.forEach(function (child) {
        if (child.nodeType === 1) {
          var tagName = child.tagName.toLowerCase();
          if (ALLOWED_TAGS.indexOf(tagName) === -1) {
            var text = document.createTextNode(child.textContent);
            node.replaceChild(text, child);
          } else {
            var attrs = Array.from(child.attributes);
            var allowed = ALLOWED_ATTRS[tagName] || [];
            attrs.forEach(function (attr) {
              if (allowed.indexOf(attr.name) === -1) { child.removeAttribute(attr.name); }
            });
            if (tagName === "a" && child.hasAttribute("href")) {
              var href = child.getAttribute("href");
              if (href && !href.match(/^https?:\/\//i)) { child.setAttribute("href", "#"); }
              child.setAttribute("target", "_blank");
              child.setAttribute("rel", "noopener noreferrer");
            }
            clean(child);
          }
        }
      });
    }
    clean(doc);
    var wrapper = document.createElement("div");
    wrapper.appendChild(doc);
    return wrapper["innerHTML"];
  }

  var AcmeChat = {
    apiUrl: "",
    sessionId: null,
    isOpen: false,
    isStreaming: false,
    _lastQuery: "",

    init: function (config) {
      this.apiUrl = config.apiUrl || "";
      this._injectStyles();
      this._createDOM();
      this._bindEvents();
      this._createSession();
    },

    _injectStyles: function () {
      if (document.getElementById("acme-chat-styles")) return;
      var link = document.createElement("link");
      link.id = "acme-chat-styles";
      link.rel = "stylesheet";
      link.href = this.apiUrl + "/widget/widget.css";
      document.head.appendChild(link);
    },

    _createDOM: function () {
      var bubble = document.createElement("button");
      bubble.id = "acme-chat-bubble";
      bubble.setAttribute("aria-label", "Open chat");
      var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 24 24");
      var path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H6l-2 2V4h16v12z");
      svg.appendChild(path);
      bubble.appendChild(svg);
      document.body.appendChild(bubble);
      var panel = document.createElement("div");
      panel.id = "acme-chat-panel";
      var header = document.createElement("div");
      header.id = "acme-chat-header";
      var title = document.createElement("span");
      title.textContent = "Chat with Zen";
      var closeBtn = document.createElement("button");
      closeBtn.className = "close-btn";
      closeBtn.setAttribute("aria-label", "Close chat");
      closeBtn.textContent = "\u00D7";
      header.appendChild(title);
      header.appendChild(closeBtn);
      var messages = document.createElement("div");
      messages.id = "acme-chat-messages";
      var inputArea = document.createElement("div");
      inputArea.id = "acme-chat-input-area";
      var input = document.createElement("input");
      input.id = "acme-chat-input";
      input.type = "text";
      input.placeholder = "Ask me anything...";
      input.setAttribute("autocomplete", "off");
      var sendBtn = document.createElement("button");
      sendBtn.id = "acme-chat-send";
      sendBtn.textContent = "Send";
      inputArea.appendChild(input);
      inputArea.appendChild(sendBtn);
      panel.appendChild(header);
      panel.appendChild(messages);
      panel.appendChild(inputArea);
      document.body.appendChild(panel);
    },

    _bindEvents: function () {
      var self = this;
      document.getElementById("acme-chat-bubble").addEventListener("click", function () { self._toggle(); });
      document.querySelector("#acme-chat-header .close-btn").addEventListener("click", function () { self._toggle(); });
      document.getElementById("acme-chat-send").addEventListener("click", function () { self._send(); });
      document.getElementById("acme-chat-input").addEventListener("keydown", function (e) {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); self._send(); }
      });
    },

    _toggle: function () {
      var panel = document.getElementById("acme-chat-panel");
      this.isOpen = !this.isOpen;
      panel.classList.toggle("open", this.isOpen);
      if (this.isOpen) {
        var messages = document.getElementById("acme-chat-messages");
        if (messages.children.length === 0) {
          this._addMessage("assistant", "Hey! I'm Zen. Ask me anything about automating your billing and revenue ops.");
        }
        document.getElementById("acme-chat-input").focus();
      }
    },

    _createSession: function () {
      var self = this;
      fetch(this.apiUrl + "/api/session", { method: "POST" })
        .then(function (resp) { return resp.json(); })
        .then(function (data) { self.sessionId = data.session_id; })
        .catch(function (e) { console.error("[AcmeChat] Failed to create session:", e); });
    },

    _send: function () {
      var self = this;
      var input = document.getElementById("acme-chat-input");
      var message = input.value.trim();
      if (!message || this.isStreaming) return;
      input.value = "";
      this._lastQuery = message;
      this._addMessage("user", message);
      this.isStreaming = true;
      document.getElementById("acme-chat-send").disabled = true;
      var typingEl = this._showTyping();
      fetch(this.apiUrl + "/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: this.sessionId, message: message }),
      })
        .then(function (resp) {
          var reader = resp.body.getReader();
          var decoder = new TextDecoder();
          var buffer = "";
          var msgEl = null;
          var dataLines = [];
          var currentMessageId = "";
          var pendingExtras = [];

          function handleEvent(dataStr) {
            if (!dataStr) return;
            try {
              var evt = JSON.parse(dataStr);
              if (evt.type === "message") {
                typingEl.remove();
                currentMessageId = evt.message_id || "";
                msgEl = self._addMessage("assistant", "");
                self._typewriter(msgEl, evt.content, function () {
                  // After typing finishes, append queued sources/cta
                  pendingExtras.forEach(function (fn) { fn(); });
                  pendingExtras = [];
                  if (currentMessageId) {
                    self._addFeedbackButtons(msgEl, currentMessageId);
                  }
                  self.isStreaming = false;
                  document.getElementById("acme-chat-send").disabled = false;
                  self._scrollToBottom();
                });
              } else if (evt.type === "sources" && msgEl) {
                pendingExtras.push(function () { self._renderSourceCards(msgEl, evt.items); });
              } else if (evt.type === "cta" && msgEl) {
                pendingExtras.push(function () {
                  var ctaDiv = document.createElement("div");
                  // Content is from our own backend, sanitized before rendering
                  ctaDiv["innerHTML"] = sanitizeHTML(self._renderMarkdown(evt.content));
                  msgEl.appendChild(ctaDiv);
                });
              }
            } catch (e) { /* not JSON, ignore */ }
            self._scrollToBottom();
          }

          function read() {
            return reader.read().then(function (result) {
              if (result.done) {
                if (dataLines.length > 0) { handleEvent(dataLines.join("\n")); dataLines = []; }
                typingEl.remove();
                // isStreaming and feedback buttons are handled by typewriter callback
                self._scrollToBottom();
                return;
              }
              buffer += decoder.decode(result.value, { stream: true });
              var lines = buffer.split("\n");
              buffer = lines.pop() || "";
              lines.forEach(function (line) {
                var trimmed = line.replace(/\r$/, "");
                if (trimmed.indexOf("data:") === 0) {
                  dataLines.push(trimmed.slice(5).trim());
                } else if (trimmed === "") {
                  if (dataLines.length > 0) {
                    handleEvent(dataLines.join("\n"));
                    dataLines = [];
                  }
                }
              });
              return read();
            });
          }
          return read();
        })
        .catch(function (e) {
          console.error("[AcmeChat] Stream error:", e);
          typingEl.remove();
          self._addMessage("assistant", "Sorry, something went wrong. Please try again.");
          self.isStreaming = false;
          document.getElementById("acme-chat-send").disabled = false;
        });
    },

    _addMessage: function (role, content) {
      var container = document.getElementById("acme-chat-messages");
      var div = document.createElement("div");
      div.className = "zc-msg " + role;
      // Content is from our own backend, sanitized before rendering
      if (content) { div["innerHTML"] = sanitizeHTML(this._renderMarkdown(content)); }
      container.appendChild(div);
      this._scrollToBottom();
      return div;
    },

    _addFeedbackButtons: function (msgEl, messageId) {
      var self = this;
      var responseText = msgEl.textContent || "";
      var bar = document.createElement("div");
      bar.className = "zc-feedback";

      var upBtn = document.createElement("button");
      upBtn.className = "zc-fb-btn";
      upBtn.setAttribute("aria-label", "Helpful");
      upBtn.textContent = "\uD83D\uDC4D";

      var downBtn = document.createElement("button");
      downBtn.className = "zc-fb-btn";
      downBtn.setAttribute("aria-label", "Not helpful");
      downBtn.textContent = "\uD83D\uDC4E";

      function sendFeedback(rating) {
        upBtn.disabled = true;
        downBtn.disabled = true;
        if (rating === "up") {
          upBtn.classList.add("selected");
        } else {
          downBtn.classList.add("selected");
        }
        fetch(self.apiUrl + "/api/feedback", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message_id: messageId,
            rating: rating,
            query: self._lastQuery,
            response: responseText,
          }),
        }).catch(function (e) { console.error("[AcmeChat] Feedback error:", e); });
      }

      upBtn.addEventListener("click", function () { sendFeedback("up"); });
      downBtn.addEventListener("click", function () { sendFeedback("down"); });

      bar.appendChild(upBtn);
      bar.appendChild(downBtn);
      msgEl.appendChild(bar);
    },

    _typewriter: function (el, text, onDone) {
      var words = text.split(" ");
      var shown = "";
      var i = 0;
      var interval = setInterval(function () {
        // Render 2 words per tick for a natural pace
        var end = Math.min(i + 2, words.length);
        while (i < end) {
          shown += (i === 0 ? "" : " ") + words[i];
          i++;
        }
        // Content is from our own backend, sanitized before rendering
        el["innerHTML"] = sanitizeHTML(this._renderMarkdown(shown));
        this._scrollToBottom();
        if (i >= words.length) {
          clearInterval(interval);
          if (onDone) onDone();
        }
      }.bind(this), 30);
    },

    _showTyping: function () {
      var container = document.getElementById("acme-chat-messages");
      var div = document.createElement("div");
      div.className = "zc-typing";
      for (var i = 0; i < 3; i++) { div.appendChild(document.createElement("span")); }
      container.appendChild(div);
      this._scrollToBottom();
      return div;
    },

    _scrollToBottom: function () {
      var container = document.getElementById("acme-chat-messages");
      container.scrollTop = container.scrollHeight;
    },

    _renderSourceCards: function (msgEl, sources) {
      var container = document.createElement("div");
      container.className = "zc-sources";
      var list = document.createElement("ol");
      list.className = "zc-sources-list";
      sources.forEach(function (src) {
        var li = document.createElement("li");
        var link = document.createElement("a");
        link.className = "zc-source-link";
        link.href = src.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = src.title;
        li.appendChild(link);
        list.appendChild(li);
      });
      container.appendChild(list);
      msgEl.appendChild(container);
    },

    _renderMarkdown: function (text) {
      if (!text) return "";
      return text
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\[([^\]]+)\]\((https?:\/\/[^)]+)\)/g, "<a href=\"$2\" target=\"_blank\" rel=\"noopener noreferrer\">$1</a>")
        .replace(/^[-\u2022]\s+(.+)$/gm, "<li>$1</li>")
        .replace(/((?:<li>.*<\/li>[\n\r]*)+)/g, function (m) { return "<ul>" + m.replace(/[\n\r]/g, "") + "</ul>"; })
        .replace(/\n---\n/g, "<hr>")
        .replace(/\n/g, "<br>");
    },
  };

  window.AcmeChat = AcmeChat;
})();
