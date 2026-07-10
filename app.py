"""
Super Tutor — 统一看板（数据看板 + AI 侧栏助手）
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path

import streamlit as st
import httpx

_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s %(message)s")

API_BASE = "http://127.0.0.1:9200"
COURSE_TYPES = ["mathematics","physics","chemistry","biology","computer_science",
                 "history","literature","english","economics","other"]

# ========================== 侧栏 ==========================

def render_sidebar():
    with st.sidebar:
        st.title("🤖 AI 学习助手")
        st.divider()
        for k in ["chat_messages","session_id","streaming","upload_complete"]:
            st.session_state.setdefault(k, [] if k == "chat_messages" else None if k == "session_id" else False)

        with st.expander("📤 上传教材", expanded=st.session_state.get("upload_expanded", False)):
            ct = st.selectbox("课程类型", COURSE_TYPES, key="sidebar_ct")
            upf = st.file_uploader("选择 PDF 文件", type=["pdf"])
            txt = st.text_area("或粘贴教材文本", height=120, placeholder="粘贴教材内容...")
            if st.button("开始解析", type="primary", use_container_width=True,
                         disabled=not (upf or (txt or "").strip())):
                _handle_upload(ct, upf, txt)

        if st.session_state.get("upload_complete"):
            st.success("✅ 教材解析完成！")
            st.session_state.upload_complete = False

        st.divider()
        _show_guide_if_empty()

        with st.container(height=400):
            for msg in st.session_state.chat_messages:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])
            if st.session_state.get("stream_content"):
                with st.chat_message("assistant"):
                    st.markdown(st.session_state.stream_content)

        col1,col2,col3,col4 = st.columns(4)
        with col1:
            if st.button("🎯 出题", use_container_width=True, disabled=st.session_state.streaming):
                _quick_send("给我出几道练习题")
        with col2:
            if st.button("💡 答疑", use_container_width=True, disabled=st.session_state.streaming):
                _quick_send("我有问题想请教")
        with col3:
            if st.button("📖 错题", use_container_width=True, disabled=st.session_state.streaming):
                _quick_send("看看我的错题")
        with col4:
            if st.button("📤 上传", use_container_width=True, disabled=st.session_state.streaming):
                st.session_state.upload_expanded = True; st.rerun()

        if prompt := st.chat_input("请输入你的问题...", disabled=st.session_state.streaming):
            _send_message(prompt); st.rerun()

def _show_guide_if_empty():
    if st.session_state.chat_messages: return
    st.markdown("**选择一种方式开始学习：**")
    c1,c2 = st.columns(2)
    with c1:
        if st.button("🎯 直接练\n一个主题", use_container_width=True): _quick_send("直接练一个主题")
    with c2:
        if st.button("✏️ 粘贴\n一道题", use_container_width=True): _quick_send("粘贴一道题让我批改")
    if st.button("📚 上传教材", use_container_width=True):
        st.session_state.upload_expanded = True; st.rerun()

def _quick_send(text: str):
    st.session_state.chat_messages.append({"role":"user","content":text})
    _send_message(text)

def _send_message(text: str):
    st.session_state.streaming = True
    st.session_state.stream_content = ""
    try:
        with httpx.Client(timeout=30) as cl:
            payload = {"question":text}
            if st.session_state.session_id: payload["session_id"] = st.session_state.session_id
            with cl.stream("POST", f"{API_BASE}/api/ask", json=payload) as resp:
                full = ""
                for line in resp.iter_lines():
                    if not line: continue
                    line = line.strip()
                    if line.startswith("data: "): line = line[6:]
                    try: ev = json.loads(line)
                    except: continue
                    t = ev.get("t")
                    if t == "text": full += ev.get("c",""); st.session_state.stream_content = full
                    elif t == "done": st.session_state.session_id = ev.get("session_id", st.session_state.session_id)
                    elif t == "error": full += f"\n\n❌ {ev.get('c','')}"; st.session_state.stream_content = full
        st.session_state.chat_messages.append({"role":"assistant","content":full})
    except Exception as e:
        st.session_state.chat_messages.append({"role":"assistant","content":f"请求失败: {e}"})
    finally:
        st.session_state.streaming = False; st.session_state.stream_content = ""; st.rerun()

def _handle_upload(course_type, uploaded_file, pasted_text):
    with st.spinner("正在解析..."):
        try:
            with httpx.Client(timeout=120) as cl:
                data = {"course_type":course_type}; files = {}
                if uploaded_file: files["file"] = (uploaded_file.name, uploaded_file.read(), "application/pdf")
                elif pasted_text: data["text"] = pasted_text
                resp = cl.post(f"{API_BASE}/api/upload", data=data, files=files or None)
            if resp.status_code == 200:
                r = resp.json()
                s = "\n".join(f"- **{k['title']}** ({k['difficulty']})" for k in r["knowledge_points"][:5])
                st.session_state.chat_messages.append({"role":"assistant","content":f"✅ 教材 **{r['title']}** 解析完成！\n\n共识别 **{r['total_kps']}** 个知识点：\n{s}\n\n你想从哪个知识点开始练习？"})
                st.session_state.upload_complete = True
            else:
                st.session_state.chat_messages.append({"role":"assistant","content":f"❌ 解析失败: {resp.json().get('detail','未知错误')}"})
        except Exception as e:
            st.session_state.chat_messages.append({"role":"assistant","content":f"❌ 上传出错: {e}"})
        st.rerun()

# ========================== 看板 ==========================

def render_dashboard():
    conn, _ = _get_db_conn()
    from backend.db.materials import list_materials
    mats = _run_async(list_materials(conn, limit=100))
    courses = sorted(set(m.get("course_type","") for m in mats if m.get("course_type")))

    # ── 顶部控制栏：筛选 + 数据状态 + 刷新 ──
    ctl_left, ctl_mid, ctl_right = st.columns([2, 1, 1])
    with ctl_left:
        cf = st.selectbox("📚 按课程筛选", ["全部"] + courses, key="dash_course", label_visibility="collapsed")
    with ctl_mid:
        mats_total = len(mats)
        from backend.db.knowledge import get_kp_stats
        kps_total = _run_async(get_kp_stats(conn)).get("total_kps", 0)
        st.caption(f"📦 教材 {mats_total} | 🧩 知识点 {kps_total}" + (" ⚠️ 数据已清空" if mats_total == 0 else ""))
    with ctl_right:
        if st.button("🔃 刷新", use_container_width=True):
            st.cache_resource.clear()
            st.rerun()
        auto = st.checkbox("🔄 5s 刷新", value=True, key="auto_refresh")

    # ── 按教材逐个删除 ──
    if mats_total > 0:
        with st.expander("🗑 清理教材数据"):
            for m in mats:
                c1, c2 = st.columns([4, 1])
                with c1:
                    st.caption(f"📘 {m['title'][:40]} ({m['course_type']})")
                with c2:
                    if st.button("🗑", key=f"del_mat_{m['material_id'][:8]}", help="删除此教材及关联数据"):
                        from backend.db.materials import delete_material
                        _run_async(delete_material(conn, m["material_id"]))
                        st.cache_resource.clear()
                        st.rerun()
            st.divider()
            if st.button("⚠️ 清空全部教材", type="secondary"):
                from backend.db.materials import delete_material
                mats_all = _run_async(list_materials(conn, limit=1000))
                for m in mats_all:
                    _run_async(delete_material(conn, m["material_id"]))
                st.cache_resource.clear()
                st.rerun()

    ct = "" if cf == "全部" else cf

    t1,t2,t3,t4 = st.tabs(["📋 知识点总览","📈 掌握度分布","📖 错题本","📅 学习日历"])
    with t1: _kp_overview(conn, ct)
    with t2: _mastery(conn, ct)
    with t3: _wrong(conn, ct)
    with t4: _calendar(conn, ct)

    # 自动刷新：渲染完后再等待
    if auto:
        import time
        st.caption(f"⏱ {time.strftime('%H:%M:%S')}（5s 后刷新）")
        time.sleep(5)
        st.rerun()

@st.cache_resource
def _get_db_conn():
    from backend.db.connection import get_connection
    loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop)
    return loop.run_until_complete(get_connection()), loop

def _run_async(coro):
    _, loop = _get_db_conn()
    try: return loop.run_until_complete(coro)
    except RuntimeError:
        import nest_asyncio; nest_asyncio.apply()
        return loop.run_until_complete(coro)

def _kp_overview(conn, ct=""):
    from backend.db.knowledge import get_kp_stats, list_kps
    from backend.db.materials import list_materials, count_materials
    import pandas as pd
    st.subheader("知识点总览")
    s = _run_async(get_kp_stats(conn, ct)); m = _run_async(list_materials(conn, course_type=ct))
    c1,c2,c3 = st.columns(3)
    c1.metric("教材数", len(m)); c2.metric("知识点总数", s.get("total_kps",0)); c3.metric("难度分类", len(s.get("by_difficulty",{})))
    rows = _run_async(list_kps(conn, course_type=ct))
    if rows:
        df = pd.DataFrame(rows)
        cs = [c for c in ["title","difficulty","mastery_level","course_type","chapter_index"] if c in df.columns]
        st.dataframe(df[cs].rename(columns={"title":"知识点","difficulty":"难度","mastery_level":"掌握度","course_type":"课程类型","chapter_index":"章节"}), use_container_width=True)
    else:
        if _run_async(count_materials(conn)) == 0:
            st.warning("⚠️ 所有教材已被删除。请通过侧栏「📤 上传教材」添加新材料。")
        else:
            st.info("暂无知识点数据。请通过侧栏上传教材。")

def _mastery(conn, ct=""):
    from backend.db.knowledge import get_kp_stats, list_kps
    import pandas as pd
    st.subheader("掌握度分布")
    s = _run_async(get_kp_stats(conn, ct)); d = s.get("mastery_distribution",{})
    c1,c2,c3 = st.columns(3)
    c1.metric("✅ 已掌握", d.get("mastered",0)); c2.metric("📖 学习中", d.get("learning",0)); c3.metric("⚠️ 需复习", d.get("need_review",0))
    st.bar_chart(pd.DataFrame({"状态":["已掌握","学习中","需复习"],"数量":[d.get("mastered",0),d.get("learning",0),d.get("need_review",0)]}).set_index("状态"))
    rows = _run_async(list_kps(conn, course_type=ct))
    if rows:
        df = pd.DataFrame(rows); df["mastery_level"] = pd.to_numeric(df["mastery_level"], errors="coerce")
        st.subheader("各难度平均掌握度")
        st.bar_chart(df.groupby("difficulty")["mastery_level"].mean())

def _wrong(conn, ct=""):
    from backend.db.wrong_book import get_wrong_stats, list_wrong, upsert_wrong, update_status, delete_by_wrong_id
    import pandas as pd
    from uuid import uuid4
    from datetime import datetime, timezone

    st.subheader("📖 错题本")
    stats = _run_async(get_wrong_stats(conn))
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("错题总数", stats.get("total",0))
    c2.metric("❌ 未解决", stats.get("unresolved",0))
    c3.metric("🔄 复习中", stats.get("reviewing",0))
    c4.metric("✅ 已解决", stats.get("resolved",0))

    # ── 手动录入错题 ──
    with st.expander("✍️ 手动录入错题"):
        with st.form("add_wrong_form"):
            stem = st.text_input("题目", placeholder="输入题目内容...")
            col_a, col_b = st.columns(2)
            with col_a:
                user_ans = st.text_input("你的答案")
            with col_b:
                correct_ans = st.text_input("正确答案")
            if st.form_submit_button("📝 录入错题本"):
                if stem and user_ans and correct_ans:
                    now = datetime.now(timezone.utc).isoformat()
                    qid = str(uuid4())
                    _run_async(conn.execute(
                        "INSERT OR IGNORE INTO questions (question_id, type, difficulty, stem, correct_answer, created_at) VALUES (?, 'short_answer', 'medium', ?, ?, ?)",
                        (qid, stem, correct_ans, now)))
                    _run_async(conn.commit())
                    _run_async(upsert_wrong(conn, qid, wrong_answer=user_ans, correct_answer=correct_ans))
                    st.success("已录入！")
                    st.rerun()
                else:
                    st.warning("三个字段都要填。")

    by_kp = stats.get("by_kp",[])
    if by_kp:
        st.subheader("错题知识点分布")
        df = pd.DataFrame(by_kp)
        st.bar_chart(df.set_index("title")["cnt"])

    st.subheader("错题详情")
    records = _run_async(list_wrong(conn, limit=30))
    if records:
        emoji_map = {"unresolved":"❌","reviewing":"🔄","resolved":"✅"}
        for r in records:
            em = emoji_map.get(r.get("resolution_status",""),"❓")
            stem = (r.get("stem")or r.get("question_id",""))[:100]
            st.markdown(
                f"{em} **{stem}**\n"
                f"   你的答案: `{r.get('wrong_answer','')}` → 正确: `{r.get('correct_answer','')}` | "
                f"错 {r.get('attempt_count',1)} 次"
            )
            wid = r["wrong_id"]
            c1,c2,_ = st.columns([1,1,3])
            with c1:
                if r["resolution_status"] != "resolved":
                    if st.button("✅ 已解决", key=f"resolve_{wid}"):
                        _run_async(update_status(conn, wid, "resolved"))
                        st.rerun()
            with c2:
                if st.button("🗑 移除", key=f"del_{wid}"):
                    _run_async(delete_by_wrong_id(conn, wid))
                    st.rerun()
    else:
        st.success("🎉 错题本为空！继续保持。")

def _calendar(conn, ct=""):
    from backend.db.practice import count_by_date
    st.subheader("学习日历")
    ds = _run_async(count_by_date(conn, days=30))
    if ds:
        import pandas as pd; df = pd.DataFrame(ds); df["date"] = pd.to_datetime(df["date"])
        st.line_chart(df.set_index("date")); st.caption(f"最近 30 天共 {df['count'].sum()} 道题")
    else: st.info("📭 暂无学习记录。去侧栏做几道题吧！")

def main():
    st.set_page_config(page_title="Super Tutor", page_icon="🎓", layout="wide")
    render_sidebar()
    st.title("🎓 Super Tutor"); st.caption("AI 智能教学系统 — 数据看板")
    st.divider()
    render_dashboard()

if __name__ == "__main__":
    main()
