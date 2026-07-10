/* Super Tutor — 前端核心逻辑 (Vue 2 + Element UI) */

/* global Vue, marked, hljs */

const API_BASE = 'http://localhost:9200';

marked.setOptions({
  breaks: true,
  highlight: function (code, lang) {
    if (lang && hljs.getLanguage(lang)) {
      try { return hljs.highlight(code, { language: lang }).value; } catch (e) {}
    }
    try { return hljs.highlightAuto(code).value; } catch (e) { return code; }
  }
});

var app = new Vue({
  el: '#app',
  data: function () {
    return {
      // --- UI 状态 ---
      dialogVisible: false,
      activeTab: 'chat',

      // --- 上传 ---
      courseType: '',
      uploadFile: null,
      uploadText: '',
      uploadLoading: false,
      uploadResult: null,
      dragOver: false,

      // --- 聊天 ---
      messages: [],
      input: '',
      loading: false,
      currentAnswer: '',
      abortController: null,
      showGuide: true,
      sessionId: null,

      // --- SSE 状态 ---
      toolStatus: '',
      currentStreamContent: '',
    };
  },

  methods: {
    // --- 弹窗 ---
    openDialog: function () {
      this.dialogVisible = true;
    },
    closeDialog: function () {
      this.dialogVisible = false;
      this.messages = [];
      this.currentAnswer = '';
      this.input = '';
      this.sessionId = null;
      this.showGuide = true;
      this.uploadResult = null;
      this.uploadFile = null;
      this.uploadText = '';
    },

    // --- Markdown ---
    renderMarkdown: function (text) {
      if (!text) return '';
      return marked.parse(text);
    },

    // --- 滚动 ---
    scrollToBottom: function () {
      this.$nextTick(function () {
        var container = this.$refs.chat;
        if (container) container.scrollTop = container.scrollHeight;
      });
    },

    // --- 引导卡 ---
    quickStart: function (text) {
      this.showGuide = false;
      this.input = text;
    },

    // --- 快捷按钮 ---
    quickAction: function (type) {
      this.showGuide = false;
      var prompts = {
        '出题': '给我出几道练习题吧',
        '答疑': '我有问题想请教',
        '我的错题': '看看我的错题'
      };
      this.input = prompts[type] || type;
    },

    // --- 上传处理 ---
    handleDrop: function (e) {
      this.dragOver = false;
      var files = e.dataTransfer.files;
      if (files.length > 0) {
        this.uploadFile = files[0];
      }
    },
    handleFileSelect: function (e) {
      var files = e.target.files;
      if (files.length > 0) {
        this.uploadFile = files[0];
      }
    },
    handleUpload: function () {
      if ((!this.uploadFile && !this.uploadText) || !this.courseType) return;

      this.uploadLoading = true;
      this.uploadResult = null;

      var formData = new FormData();
      formData.append('course_type', this.courseType);
      if (this.uploadFile) {
        formData.append('file', this.uploadFile);
      } else {
        formData.append('text', this.uploadText);
      }

      var self = this;
      fetch(API_BASE + '/api/upload', {
        method: 'POST',
        body: formData
      })
      .then(function (resp) {
        if (!resp.ok) return resp.json().then(function (e) { throw new Error(e.detail || '上传失败'); });
        return resp.json();
      })
      .then(function (data) {
        self.uploadResult = data;
        self.showGuide = false;
        // 自动发送一条确认消息到对话
        self.messages.push({
          role: 'assistant',
          content: '✅ 教材 **' + data.title + '** 解析完成！共识别 **' + data.total_kps + '** 个知识点。\n\n' +
            data.knowledge_points.slice(0, 5).map(function (kp) {
              return '- **' + kp.title + '** (' + kp.difficulty + ')';
            }).join('\n') +
            '\n\n你想从哪个知识点开始练习？'
        });
      })
      .catch(function (err) {
        self.$message.error('上传失败: ' + err.message);
      })
      .finally(function () {
        self.uploadLoading = false;
      });
    },
    goToChat: function () {
      this.activeTab = 'chat';
    },

    // --- 发送消息 ---
    sendMessage: function () {
      var question = this.input.trim();
      if (!question || this.loading) return;

      this.messages.push({ role: 'user', content: question });
      this.input = '';
      this.loading = true;
      this.currentAnswer = '';
      this.currentStreamContent = '';
      this.toolStatus = '';
      this.showGuide = false;
      this.scrollToBottom();

      this.abortController = new AbortController();
      var self = this;

      fetch(API_BASE + '/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question: question,
          session_id: self.sessionId || null
        }),
        signal: this.abortController.signal
      })
      .then(function (response) {
        if (!response.ok) throw new Error('请求失败: ' + response.status);
        return response.body.getReader();
      })
      .then(function (reader) {
        var decoder = new TextDecoder();
        var buffer = '';

        function read() {
          return reader.read().then(function (result) {
            if (result.done) {
              self.loading = false;
              self.toolStatus = '';
              if (self.currentStreamContent) {
                self.messages.push({ role: 'assistant', content: self.currentStreamContent });
                self.currentStreamContent = '';
              }
              self.currentAnswer = '';
              self.scrollToBottom();
              return;
            }

            buffer += decoder.decode(result.value, { stream: true });
            var lines = buffer.split('\n\n');
            buffer = lines.pop();

            for (var i = 0; i < lines.length; i++) {
              var line = lines[i].trim();
              if (!line) continue;
              // Strip "data: " prefix if present (SSE spec format)
              if (line.indexOf('data: ') === 0) { line = line.slice(6); }
              line = line.trim();
              if (!line) continue;

              try {
                var event = JSON.parse(line);
                var t = event.t;

                if (t === 'text') {
                  self.currentStreamContent += event.c || '';
                  self.currentAnswer = self.currentStreamContent;
                  self.scrollToBottom();

                } else if (t === 'tool_start') {
                  var nameMap = {
                    'retrieve_context': '🔍 检索知识库',
                    'generate_questions': '📝 生成题目',
                    'grade_answer': '✅ 批改答案',
                    'get_kb_summary': '📊 查询概况',
                    'get_mastery': '📈 查询掌握度',
                    'get_wrong_questions': '📖 查询错题',
                    'start_socratic': '🧠 苏格拉底引导',
                    'continue_socratic': '🧠 继续引导'
                  };
                  self.toolStatus = nameMap[event.name] || '⚙️ ' + event.name;

                } else if (t === 'tool_end') {
                  self.toolStatus = '';

                } else if (t === 'done') {
                  self.sessionId = event.session_id;
                  self.loading = false;
                  self.toolStatus = '';
                  if (self.currentStreamContent) {
                    self.messages.push({ role: 'assistant', content: self.currentStreamContent });
                    self.currentStreamContent = '';
                  }
                  self.currentAnswer = '';
                  self.scrollToBottom();

                } else if (t === 'error') {
                  self.$message.error(event.c || '处理出错');
                  self.loading = false;
                  self.toolStatus = '';
                }
              } catch (e) {}
            }

            return read();
          });
        }

        return read();
      })
      .catch(function (err) {
        if (err.name === 'AbortError') return;
        self.$message.error('请求失败: ' + err.message);
        self.loading = false;
        self.toolStatus = '';
      });
    },
  },
});
