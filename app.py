import os, tempfile, subprocess
import streamlit as st
from faster_whisper import WhisperModel

st.set_page_config(page_title="ClipMaker AI", page_icon="🎬", layout="centered")
st.title("🎬 ClipMaker AI")
st.caption("আপনার লম্বা ভিডিও থেকে ছোট ক্লিপ তৈরির প্রাথমিক সংস্করণ")

st.info("এটি একটি প্রাথমিক MVP। ভিডিওর কথা শনাক্ত করে সম্ভাব্য ক্লিপ সাজায়; কোন অংশ ভাইরাল হবে তা নিশ্চিত করে না।")

uploaded = st.file_uploader("ভিডিও আপলোড করুন", type=["mp4", "mov", "mkv", "webm"])
duration_choice = st.selectbox("প্রতি ক্লিপের দৈর্ঘ্য", [30, 60, 90], index=1)
language_choice = st.selectbox("ভিডিওর ভাষা", ["স্বয়ংক্রিয়", "বাংলা", "ইংরেজি"], index=0)

@st.cache_resource
def load_model():
    # ছোট মডেল দিয়ে শুরু: কম রিসোর্স লাগে, তবে নির্ভুলতা/গতি ডিভাইসভেদে বদলাবে।
    return WhisperModel("tiny", device="cpu", compute_type="int8")

def run_cmd(args):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-2500:])
    return p

def sec_to_stamp(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds//3600:02}:{(seconds%3600)//60:02}:{seconds%60:02}"

if uploaded:
    st.video(uploaded)
    if st.button("ক্লিপ তৈরি করুন", type="primary", use_container_width=True):
        workdir = tempfile.mkdtemp(prefix="clipmaker_")
        input_path = os.path.join(workdir, uploaded.name.replace("/", "_"))
        with open(input_path, "wb") as f:
            f.write(uploaded.getbuffer())

        try:
            with st.spinner("ভিডিওর কথা শনাক্ত করা হচ্ছে… প্রথমবার মডেল ডাউনলোড হতে পারে।"):
                model = load_model()
                lang = {"বাংলা": "bn", "ইংরেজি": "en"}.get(language_choice)
                segments, info = model.transcribe(input_path, language=lang, vad_filter=True)
                transcript = list(segments)

            if not transcript:
                st.warning("ভিডিওতে শনাক্ত করার মতো বক্তব্য পাওয়া যায়নি।")
                st.stop()

            # প্রাথমিক পদ্ধতি: বক্তব্যের ধারাবাহিকতা ধরে নির্দিষ্ট দৈর্ঘ্যের উইন্ডো।
            total_end = transcript[-1].end
            clip_len = int(duration_choice)
            candidates = []
            start = 0.0
            while start < total_end:
                end = min(start + clip_len, total_end)
                if end - start >= min(12, clip_len * 0.5):
                    words = " ".join(s.text.strip() for s in transcript if s.start < end and s.end > start)
                    if words.strip():
                        candidates.append((start, end, words))
                start += clip_len

            st.success(f"ভাষা শনাক্ত: {info.language} | সম্ভাব্য ক্লিপ: {len(candidates)}")
            st.subheader("ভিডিও ক্লিপ")
            for i, (start, end, words) in enumerate(candidates, 1):
                out_path = os.path.join(workdir, f"clip_{i}.mp4")
                with st.spinner(f"ক্লিপ {i} তৈরি হচ্ছে…"):
                    run_cmd([
                        "ffmpeg", "-y", "-ss", str(start), "-i", input_path,
                        "-t", str(end-start), "-vf",
                        "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out_path
                    ])
                st.markdown(f"**ক্লিপ {i}** · {sec_to_stamp(start)} – {sec_to_stamp(end)}")
                st.caption(words[:500] + ("…" if len(words) > 500 else ""))
                with open(out_path, "rb") as f:
                    st.download_button(
                        f"ক্লিপ {i} ডাউনলোড করুন",
                        data=f.read(),
                        file_name=f"clip_{i}.mp4",
                        mime="video/mp4",
                        key=f"download_{i}",
                        use_container_width=True
                    )
        except FileNotFoundError:
            st.error("FFmpeg পাওয়া যায়নি। সার্ভারে FFmpeg ইনস্টল করতে হবে।")
        except Exception as e:
            st.error(f"প্রসেসিং সম্পন্ন হয়নি: {e}")
else:
    st.markdown("**শুরু করতে:** উপরের ঘরে একটি ভিডিও আপলোড করুন।")
    st.caption("প্রথম সংস্করণে YouTube লিংক, লগইন, সাবটাইটেল বার্ন-ইন ও উন্নত AI highlight ranking নেই।")
