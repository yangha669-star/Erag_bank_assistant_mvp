import { createApp } from 'vue/dist/vue.esm-bundler.js';
import axios from 'axios';
import './style.css';
import { formatResponse, formatTranscript } from './transcript.js';
import { linkCitations, safeSourceUrl } from './sources.js';


// =========================================================
// 从浏览器本地读取历史聊天
// =========================================================

function loadSavedMessages() {

  try {

    const saved = localStorage.getItem(
      'icbc_rag_messages'
    );

    if (!saved) {
      return [];
    }

    const messages = JSON.parse(saved);
    return Array.isArray(messages) ? messages : [];

  } catch (e) {

    console.error(
      '读取聊天记录失败：',
      e
    );

    return [];

  }

}


const App = {

  // =======================================================
  // 页面数据
  // =======================================================

  data() {

    return {

      question: '',
      navHint: '',

      messages:
        loadSavedMessages(),

      loading: false,

      error: '',


      health: {

        status: '检查中',

        index_ready: false,

        chunks: 0

      },


      examples: [

        '牡丹信用卡申请需要满足哪些条件？',

        '牡丹信用卡自动还款业务怎么办理？',

        '工商银行借记卡密码连续输错三次怎么办？',

        '工商银行电子银行包括哪些服务？',

        '牡丹国际借记卡有哪些主要功能？'

      ]

    };

  },


  // =======================================================
  // 自动保存聊天记录
  // =======================================================

  watch: {

    messages: {

      deep: true,

      handler(value) {

        try {

          localStorage.setItem(

            'icbc_rag_messages',

            JSON.stringify(
              value
            )

          );

        } catch (e) {

          console.error(
            '保存聊天记录失败：',
            e
          );

        }

      }

    }

  },


  // =======================================================
  // 页面加载
  // =======================================================

  async mounted() {
    if (this.messages.at(-1)?.role === 'user') {
      this.question = this.messages.at(-1).content;
    }

    await this.checkHealth();

    this.$nextTick(() => {

      window.scrollTo({

        top:
          document.body.scrollHeight,

        behavior: 'auto'

      });

    });

  },


  methods: {
    safeSourceUrl,
    openCitation(event) {
      const citation = event.target.closest('.citation-link');
      if (!citation) return;
      event.preventDefault();
      const card = document.getElementById(citation.hash.slice(1));
      if (!card) return;
      card.open = true;
      card.scrollIntoView({block: 'start'});
      card.querySelector('summary')?.focus({preventScroll: true});
    },
    focusQuestion() {
      this.navHint = '';
      const input = this.$refs.questionInput;
      input?.scrollIntoView({block:'nearest'});
      input?.focus({preventScroll:true});
    },

    focusSources() {
      // Latest answer or retrieval-only response with a source panel.
      const panels = this.$el.querySelectorAll('.sources-panel');
      if (!panels.length) {
        this.navHint = '还没有可查看的来源。先发送一个问题，或点「官方知识检索」查看资料。';
        return;
      }
      this.navHint = '';
      const panel = panels[panels.length - 1];
      const first = panel.querySelector('details');
      if (first) first.open = true;
      panel.scrollIntoView({block:'start'});
      panel.focus({preventScroll:true});
    },

    async copyResponse(message, event) {
      const button = event.currentTarget;
      const text = formatResponse(message);
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        button.textContent = '已复制';
      } catch {
        button.textContent = '复制失败，可导出对话';
      }
      window.setTimeout(() => { button.textContent = '复制回答与来源'; }, 2400);
    },

    exportConversation() {
      const transcript = formatTranscript(this.messages);
      if (!transcript) return;
      const link = document.createElement('a');
      link.href = URL.createObjectURL(new Blob([transcript], { type: 'text/markdown;charset=utf-8' }));
      link.download = '银行问答记录-' + new Date().toISOString().replace(/[:.]/g, '-') + '.md';
      document.body.appendChild(link);
      link.click();
      const url = link.href;
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    },



    // =====================================================
    // 后端健康检查
    // =====================================================

    async checkHealth() {

      try {

        const {
          data
        } = await axios.get(

          'http://127.0.0.1:8000/health'

        );


        this.health =
          data;


      } catch (e) {


        this.health = {

          status: 'offline',

          index_ready: false,

          chunks: 0

        };

      }

    },


    // =====================================================
    // 点击示例问题
    // =====================================================

    useExample(text) {

      this.question =
        text;

    },


    // =====================================================
    // 清空全部聊天
    // =====================================================

    clearAll() {

      this.question = '';

      this.messages = [];

      this.error = '';


      localStorage.removeItem(
        'icbc_rag_messages'
      );

    },


    // =====================================================
    // 发送问题
    // =====================================================

    async ask() {


      const currentQuestion =
        this.question.trim();


      if (
        !currentQuestion
        || this.loading
      ) {

        return;

      }


      if (currentQuestion.length < 2) {
        this.error = '请至少输入两个字，例如「副卡」。';
        return;
      }
      this.loading = true;
      this.error = '';
      const last = this.messages.at(-1);
      const retrying = last?.role === 'user' && last.content === currentQuestion;


      // ===================================================
      // 在加入当前问题之前获取历史消息
      //
      // 只发送最近8条，避免Prompt无限增长
      // ===================================================

      const history =
        (retrying ? this.messages.slice(0, -1) : this.messages)
          .slice(-8)

          .map(
            item => ({

              role:
                item.role,

              content:
                String(item.content ?? '').slice(0, 4000)
            })
          );


      // ===================================================
      // 当前用户问题追加到聊天记录
      // ===================================================

      if (!retrying) this.messages.push({

        role: 'user',

        content:
          currentQuestion,

        sources: []

      });


      // 清空输入框
      this.question = '';


      // 自动滚动
      this.scrollToBottom();


      try {


        const {
          data
        } = await axios.post(

          'http://127.0.0.1:8000/api/chat',

          {

            question:
              currentQuestion,

            history:
              history

          }

        );


        // =================================================
        // AI回答追加
        // =================================================

        this.messages.push({

          role:
            'assistant',

          content:
            data.answer
            || '当前知识库暂未返回有效答案。',
          status: data.status,
          notice: data.notice,

          sources:
            data.sources
            || []

        });


        this.scrollToBottom();


      } catch (e) {


        console.error(
          e
        );


        const detail = e?.response?.data?.detail;
        if (typeof detail === 'string' && e.response.status < 500) {
          this.error = detail;
        } else if (!e.response) {
          this.error = '无法连接本地问答服务。请确认后端已启动，然后重新发送。';
        } else {
          this.error = '本地问答服务暂时出错。请稍后重新发送。';
        }
        this.question = currentQuestion;

        this.scrollToBottom();


      } finally {


        this.loading =
          false;


        this.$nextTick(() => {

          this.scrollToBottom();

        });

      }

    },


    // =====================================================
    // 页面滚动到底部
    // =====================================================

    scrollToBottom() {

      this.$nextTick(() => {

        window.scrollTo({

          top:
            document.body.scrollHeight,

          behavior:
            'smooth'

        });

      });

    },


    // =====================================================
    // 回答格式化
    // =====================================================

    formatAnswer(text, sources, messageIndex) {

  if (!text) {
    return '';
  }

  let result = text;

  // =========================================
  // 先处理模型输出中的 Markdown 转义字符
  // =========================================

  result = result
    .replace(/\\-/g, '-')
    .replace(/\\>/g, '>')
    .replace(/\\\./g, '.')
    .replace(/\\#/g, '#')
    .replace(/\\\*/g, '*');


  // =========================================
  // HTML转义
  // =========================================

  result = result
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');


  // =========================================
  // 标题
  // =========================================

  result = result.replace(
    /^### (.*?)$/gm,
    '<h3>$1</h3>'
  );

  result = result.replace(
    /^## (.*?)$/gm,
    '<h2>$1</h2>'
  );

  result = result.replace(
    /^# (.*?)$/gm,
    '<h1>$1</h1>'
  );


  // =========================================
  // 加粗
  // =========================================

  result = result.replace(
    /\*\*(.*?)\*\*/g,
    '<strong>$1</strong>'
  );


  // =========================================
  // 引用
  // =========================================

  result = result.replace(
    /^&gt;\s?(.*?)$/gm,
    '<blockquote>$1</blockquote>'
  );


  // =========================================
  // 无序列表
  // =========================================

  result = result.replace(
    /^-\s+(.*?)$/gm,
    '<div class="answer-list-item">• $1</div>'
  );


  // =========================================
  // 减少连续空行
  // =========================================

  result = result.replace(
    /\n{3,}/g,
    '\n\n'
  );


  // =========================================
  // 换行
  // =========================================

  result = result.replace(
    /\n/g,
    '<br>'
  );


  return linkCitations(result, sources, messageIndex);
},

    // =====================================================
    // 相似度格式化
    // =====================================================

    formatScore(score) {


      const value =
        Number(
          score
        );


      if (
        Number.isNaN(
          value
        )
      ) {

        return '-';

      }


      return (

        (
          value * 100
        ).toFixed(2)

        + '%'

      );

    }

  },


  // =======================================================
  // 页面模板
  // =======================================================

  template: `

    <div class="app-shell">


      <!-- ================================================= -->
      <!-- 左侧栏 -->
      <!-- ================================================= -->

      <aside class="sidebar">


        <!-- 品牌区域 -->

        <div class="brand">


          <div class="brand-icon">

            ICBC

          </div>


          <div>


            <div class="brand-title">

              ICBC BankRAG

            </div>


            <div class="brand-sub">

              工商银行知识助手

            </div>


          </div>


        </div>



        <!-- ================================================= -->
        <!-- 系统功能 -->
        <!-- ================================================= -->

        <nav class="side-section primary-nav" aria-label="项目导航">


          <p class="side-label">

            系统功能

          </p>


          <button type="button" class="nav-item active" @click="focusQuestion"><span class="nav-icon" aria-hidden="true">◉</span>工行业务问答</button>


          <a class="nav-item" href="./knowledge.html#search"><span class="nav-icon" aria-hidden="true">▤</span>官方知识检索</a>


          <button type="button" class="nav-item" @click="focusSources"><span class="nav-icon" aria-hidden="true">◇</span>来源追溯</button>
          <p v-if="navHint" class="nav-hint" role="status">{{ navHint }}</p>


        </nav>



        <!-- ================================================= -->
        <!-- 示例问题 -->
        <!-- ================================================= -->

        <div class="side-section">


          <p class="side-label">

            工行业务示例

          </p>


          <button

            v-for="item in examples"

            :key="item"

            class="example-button"

            @click="useExample(item)"

          >

            {{ item }}

          </button>


        </div>



        <!-- ================================================= -->
        <!-- 系统状态 -->
        <!-- ================================================= -->

        <div class="system-status">


          <div class="status-title">

            工行知识库状态

          </div>


          <div class="status-row">


            <span

              class="status-dot"

              :class="
                health.index_ready
                ? 'online'
                : 'offline'
              "

            ></span>


            <span>

              {{

                health.index_ready

                  ? '工商银行知识库已就绪'

                  : '知识库未就绪'

              }}

            </span>


          </div>


          <div class="status-data">


            <span>

              官方知识片段

            </span>


            <strong>

              {{ health.chunks }}

            </strong>


          </div>


          <div class="status-data">


            <span>

              RAG服务

            </span>


            <strong>

              {{

                health.status === 'ok'

                  ? '正常'

                  : '异常'

              }}

            </strong>


          </div>


        </div>


      </aside>



      <!-- ================================================= -->
      <!-- 主内容区 -->
      <!-- ================================================= -->

      <main class="main-content">


        <!-- ================================================= -->
        <!-- 顶部 -->
        <!-- ================================================= -->

        <header class="topbar">


          <div>


            <p class="top-tag">

              ICBC RAG KNOWLEDGE ASSISTANT

            </p>


            <h1>

              中国工商银行业务知识智能问答助手

            </h1>


          </div>


          <div class="top-status">


            <span

              class="status-dot"

              :class="
                health.index_ready
                ? 'online'
                : 'offline'
              "

            ></span>


            {{

              health.index_ready

                ? '工商银行知识库运行中'

                : '知识库未连接'

            }}


          </div>


        </header>



        <!-- ================================================= -->
        <!-- 初始欢迎区域 -->
        <!-- ================================================= -->

        <section

          v-if="messages.length === 0"

          class="intro-card"

        >


          <div class="intro-icon">

            AI

          </div>


          <div>


            <h2>

              您好，我是工商银行业务知识助手

            </h2>


            <p>

              本系统基于中国工商银行官方业务资料构建知识库，
              结合向量检索、业务意图识别、混合重排序与大语言模型，
              为您提供工商银行业务知识问答，并支持官方资料来源追溯。

            </p>


          </div>


        </section>



        <!-- ================================================= -->
        <!-- 连续聊天 -->
        <!-- ================================================= -->

        <template

          v-for="(message,index) in messages"

          :key="index"

        >


          <!-- ================================================= -->
          <!-- 用户消息 -->
          <!-- ================================================= -->

          <section

            v-if="
              message.role === 'user'
            "

            class="message user-message"

          >


            <div class="avatar user-avatar">

              我

            </div>


            <div class="message-content">


              <div class="message-name">

                用户

              </div>


              <div class="message-bubble user-bubble">

                {{ message.content }}

              </div>


            </div>


          </section>



          <!-- ================================================= -->
          <!-- AI回答 -->
          <!-- ================================================= -->

          <section

            v-else

            class="message ai-message"

          >


            <div class="avatar ai-avatar">

              AI

            </div>


            <div class="message-content">


              <div class="message-name">

                工商银行业务助手

              </div>


              <div class="message-bubble ai-bubble">


                <div

                  class="answer"
                  @click="openCitation"

                  v-html="
                    formatAnswer(
                      message.content, message.sources || [], index
                    )
                  "

                ></div>


                <button type="button" class="transcript-action" @click="copyResponse(message, $event)">
                  复制回答与来源
                </button>

                <div class="answer-footer">

                  {{ message.notice || (message.status === 'insufficient_evidence'
                    ? '没有足够依据，不提供猜测。'
                    : '课程演示，非银行官方服务。请勿输入账号、验证码、身份证号等个人信息。') }}

                </div>


              </div>



              <!-- ============================================= -->
              <!-- 当前AI回答对应的检索来源 -->
              <!-- ============================================= -->

              <section

                v-if="
                  message.sources
                  && message.sources.length
                "

                class="sources-panel" tabindex="-1" aria-label="最近可查阅的资料来源"

              >


                <div class="sources-header">


                  <div>


                    <h2>

                      工商银行官方资料来源

                    </h2>


                    <p>

                      本次回答检索到

                      {{
                        message.sources.length
                      }}

                      个相关知识片段

                    </p>


                  </div>


                </div>



                <details

                  v-for="
                    (s,sIndex)
                    in message.sources
                  "

                  :key="
                    s.source
                    + s.chunk_id
                    + sIndex
                  "

                  class="source-card"
                  :id="'source-' + index + '-' + (s.reference_id ?? (sIndex + 1))"

                >


                  <summary>


                    <div class="source-number">

                      {{ s.reference_id ?? (sIndex + 1) }}

                    </div>


                    <div class="source-info">


                      <div class="source-name">

                        {{ s.source }}

                      </div>


                      <div class="source-meta">

                        <span v-if="s.publish_date">{{ s.publish_date }} · </span>
                        <span v-if="s.document_status">{{ s.document_status }} · </span>
                        片段
                        {{ s.chunk_id }}

                        ·

                        向量相似度

                        {{
                          formatScore(
                            s.score
                          )
                        }}

                      </div>


                    </div>


                    <div class="source-arrow">

                      ▼

                    </div>


                  </summary>



                  <div class="source-text">

                    {{ s.text }}

                  </div>


                  <a v-if="safeSourceUrl(s.source_url)" class="source-original"
                    :href="safeSourceUrl(s.source_url)" target="_blank" rel="noopener noreferrer">查看官方原文（新窗口）</a>
                </details>


              </section>


            </div>


          </section>


        </template>



        <!-- ================================================= -->
        <!-- AI加载状态 -->
        <!-- ================================================= -->

        <section

          v-if="loading"

          class="message ai-message"

        >


          <div class="avatar ai-avatar">

            AI

          </div>


          <div class="message-content">


            <div class="message-name">

              工商银行业务助手

            </div>


            <div class="message-bubble ai-bubble">


              <div class="loading-row">


                <span class="loading-dot"></span>

                <span class="loading-dot"></span>

                <span class="loading-dot"></span>


                <span>

                  正在检索课程知识库并生成回答……

                </span>


              </div>


            </div>


          </div>


        </section>



        <!-- ================================================= -->
        <!-- 错误提示 -->
        <!-- ================================================= -->

        <div

          v-if="error"

          class="error-box"
          role="alert"

        >

          {{ error }}

        </div>



        <!-- ================================================= -->
        <!-- 输入区 -->
        <!-- ================================================= -->

        <section class="input-area">


          <textarea ref="questionInput" aria-label="业务问题" maxlength="1000" :readonly="loading"

            v-model="question"

            @keyup.ctrl.enter="ask"

            placeholder="请输入您想咨询的工商银行业务问题……"

          ></textarea>



          <div class="input-footer">


            <span class="input-tip">

              支持连续追问
              ·
              Ctrl + Enter 快速发送

            </span>



            <div class="input-actions">


              <button type="button" class="transcript-action" @click="exportConversation"
                :disabled="loading || !messages.some(m => m.role === 'user')">
                导出对话
              </button>

              <button

                class="clear-button"
                :disabled="loading"

                @click="clearAll"

              >

                清空对话

              </button>


              <button

                class="send-button"

                @click="ask"

                :disabled="
                  loading
                  || !question.trim()
                "

              >

                {{

                  loading

                    ? '生成中...'

                    : '发送问题'

                }}

              </button>


            </div>


          </div>


        </section>


      </main>


    </div>

  `

};


createApp(
  App
).mount(
  '#app'
);

document.body.insertAdjacentHTML("beforeend", '<a href="./knowledge.html" style="position:fixed;right:1rem;bottom:1rem;z-index:10;padding:.65rem .9rem;background:#fff;color:#8b1825;border:1px solid #dcb8bc;border-radius:.6rem">知识库管理</a>');
