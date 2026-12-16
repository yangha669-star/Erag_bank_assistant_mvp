# 基于 RAG 的银行业务知识问答助手

这是一个使用公开银行和监管资料的本地演示项目。前端采用 Vue 3，后端采用 FastAPI，使用 BGE 中文模型和 FAISS 检索资料。页面支持连续追问、查看来源、按关键词搜索知识库和导出对话。

## 在 Windows 上打开项目

准备 **Python 3.11** 和 **Node.js 22**。安装 Python 时可勾选将 Python 加入 PATH。通过 GitHub 的 **Code → Download ZIP** 下载并解压项目，或用 Git 克隆。

```powershell
git clone https://github.com/yangha669-star/Erag_bank_assistant_mvp.git
cd Erag_bank_assistant_mvp
```

在项目根目录打开两个 PowerShell 窗口，一个运行后端，一个运行前端。

### 1. 安装并启动后端

第一个窗口执行下面的命令。第一次安装 Python 依赖并下载 BGE 模型需要网络。下载完成后，后端使用本地模型和已附带的索引提供检索。

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-zh-v1.5')"
$env:BANKRAG_OFFLINE = "1"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

浏览器打开 [后端状态](http://127.0.0.1:8000/health)，看到 `"index_ready": true` 就可以使用现有知识库。平时重启只需在 `backend` 目录执行上面最后两行。

### 2. 安装并启动前端

第二个窗口从项目根目录执行下面的命令。第一次运行 `npm.cmd ci` 会安装锁定版本的前端依赖。以后启动时可直接执行最后一行。

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

保持两个窗口运行，打开 [问答首页](http://127.0.0.1:5173/)。

## 演示一次完整查询

1. 在首页输入「牡丹信用卡申请需要满足哪些条件？」，等本轮结果出现。
2. 留在同一对话，输入「那副卡呢？」。本地离线模式会展示检索到的资料片段。
3. 点「来源追溯」或展开资料卡，查看《牡丹信用卡章程》中的主卡和副卡条款。
4. 打开「官方知识检索」，搜索「信用报告 异议」或「定期存款 提前支取」。多个关键词用空格隔开，有官方链接的结果可以打开对应出处。
5. 点「复制回答与来源」复制内容，或点「导出对话」下载 Markdown。

仓库已带有 `backend/data/source_docs/` 中的公开资料和 `backend/data/index/` 中的索引。新增公开资料后，在「知识库管理」上传文档，再点「重建索引」让新增内容参与检索。

## 页面或接口打不开

| 看到的情况 | 检查方法 |
| --- | --- |
| 打不开问答首页 | 确认第二个窗口仍在运行，地址是 `http://127.0.0.1:5173/`。 |
| 页面提示后端未就绪 | 打开 `http://127.0.0.1:8000/health`，查看第一个窗口里是否有启动错误。 |
| 先提示找不到 BGE 模型 | 在 `backend` 目录完成上面的模型下载命令，再重启后端。 |
| 端口已被占用 | 关闭占用 5173 或 8000 的旧服务，再按教程启动。 |

两个地址都指向运行服务的电脑。换一台电脑使用时，在那台电脑上按照本页教程启动前端和后端。本项目面向公开资料的课程演示，请以银行当前发布的正式规定为准。

## 运行测试

后端在 `backend` 目录执行。

```powershell
$env:BANKRAG_OFFLINE = "1"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

前端在 `frontend` 目录执行。

```powershell
node --test
npm.cmd run build
```
