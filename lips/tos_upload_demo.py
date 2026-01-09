import streamlit as st
import tos
import os
import requests
import json
import time
import base64
from dotenv import load_dotenv
from volcengine.visual.VisualService import VisualService

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(page_title="TOS File Upload & Voice Clone", layout="wide")

if 'mp3_url' not in st.session_state:
    st.session_state['mp3_url'] = ""
if 'mp4_url' not in st.session_state:
    st.session_state['mp4_url'] = ""

st.title("Volcengine TOS Upload & Voice Clone Demo")

# Sidebar Configuration
with st.sidebar:
    st.header("Configuration")
    
    # Access Keys (Loaded from .env by default)
    ak = st.text_input("Access Key (AK)", value=os.getenv("VOLC_ACCESSKEY", ""), type="password")
    sk = st.text_input("Secret Key (SK)", value=os.getenv("VOLC_SECRETKEY", ""), type="password")
    
    # TOS Settings
    endpoint = st.text_input("Endpoint", value=os.getenv("VOLC_TOS_ENDPOINT", "tos-cn-beijing.volces.com"))
    region = st.text_input("Region", value=os.getenv("VOLC_REGION", "cn-beijing"))
    bucket_name = st.text_input("Bucket Name", value=os.getenv("VOLC_TOS_BUCKET", "ark-auto-2106514223-cn-beijing-default"))
    
    # Voice Settings
    st.subheader("Voice Settings")
    speaker_id = st.text_input("Speaker ID", value="S_DmY6nxTP1", help="The ID of the speaker voice to use")
    appid = st.text_input("App ID", value=os.getenv("VOLC_APPID", "8463760172"))
    access_token = st.text_input("Access Token", value=os.getenv("VOLC_ACCESSTOKEN", "G7eei2ETTIweoucqWd2iUUEobzMEJBG1"), type="password")
    
    st.markdown("---")
    st.caption("Using Volcengine TOS SDK & Voice Clone API")

def upload_to_tos(file_obj, object_key):
    """Uploads a file object to TOS."""
    try:
        # Increase socket_timeout to avoid timeouts on large files (default is 30s)
        # connection_timeout is not supported in this version of SDK, removing it.
        client = tos.TosClientV2(ak, sk, endpoint, region, socket_timeout=36000)
        
        # Ensure we read from the beginning of the file
        file_obj.seek(0)
        
        # Check if bucket exists, if not create it (optional, usually bucket exists)
        try:
            client.head_bucket(bucket_name)
        except tos.exceptions.TosClientError as e:
            if e.status_code == 404:
                st.warning(f"Bucket {bucket_name} not found. Trying to create...")
                client.create_bucket(bucket_name)
                st.success(f"Bucket {bucket_name} created.")
            else:
                raise e

        # Upload
        client.put_object(bucket_name, object_key, content=file_obj)
        
        # Construct URL
        # Handle endpoint format (strip protocol if present to standardise)
        clean_endpoint = endpoint.replace("https://", "").replace("http://", "")
        url = f"https://{bucket_name}.{clean_endpoint}/{object_key}"
        
        return True, f"Successfully uploaded {object_key}", url
    except Exception as e:
        return False, str(e), None

def submit_voice_clone_task(text, speaker_id):
    """Submits a TTS task using the Voice Clone API"""
    url = "https://openspeech.bytedance.com/api/v1/tts"
    
    # Use the Resource-Id for Voice Clone synthesis (usually volc.megatts.voiceclone or similar)
    # The error [resource_id=tts.sync.level1] implies we need to explicitly set the correct Voice Clone resource
    headers = {
        "Authorization": f"Bearer;{access_token}",
        "Content-Type": "application/json",
        "Resource-Id": "volc.megatts.voiceclone"
    }
    
    request_json = {
        "app": {
            "appid": appid,
            "token": access_token,
            "cluster": "volcano_icl"
        },
        "user": {
            "uid": "demo_user"
        },
        "audio": {
            "voice_type": speaker_id,
            "encoding": "mp3",
            "speed_ratio": 1.0,
            "volume_ratio": 1.0,
            "pitch_ratio": 1.0,
        },
        "request": {
            "reqid": str(int(time.time() * 1000)),
            "text": text,
            "text_type": "plain",
            "operation": "query",
            "with_frontend": 1,
            "frontend_type": "unitTson"
        }
    }

    try:
        response = requests.post(url, json=request_json, headers=headers)
        if response.status_code == 200:
            resp_data = response.json()
            if "data" in resp_data and resp_data["data"]:
                return True, resp_data["data"], None
            else:
                 return False, None, f"API Error: {resp_data}"
        else:
            return False, None, f"HTTP Error {response.status_code}: {response.text}"
    except Exception as e:
        return False, None, str(e)

# Main Content
# Text Input for Voice Synthesis
st.subheader("Text to Speech Generation (Voice Clone)")
text_input = st.text_area("Enter text to synthesize:", height=100, placeholder="Type your text here...")

if st.button("Generate Speech"):
    if not (appid and access_token and speaker_id and text_input):
        st.error("Please ensure App ID, Access Token, Speaker ID, and Text are provided.")
    else:
        with st.spinner("Generating speech..."):
            success, audio_data, error_msg = submit_voice_clone_task(text_input, speaker_id)
            
            if success:
                st.success("Speech generated successfully!")
                # Decode base64 audio
                audio_bytes = base64.b64decode(audio_data)
                st.audio(audio_bytes, format='audio/mp3')
                
                # Download button
                st.download_button(
                    label="Download MP3",
                    data=audio_bytes,
                    file_name=f"generated_speech_{speaker_id}.mp3",
                    mime="audio/mp3"
                )
            else:
                st.error(f"Generation failed: {error_msg}")

st.markdown("---")

col1, col2 = st.columns(2)

with col1:
    st.subheader("1. Upload Audio (MP3)")
    mp3_file = st.file_uploader("Choose an MP3 file", type=["mp3"])
    
    if mp3_file:
        st.audio(mp3_file, format='audio/mp3')
        if st.button("Upload MP3"):
            if not (ak and sk and bucket_name):
                st.error("Please configure AK, SK, and Bucket Name in the sidebar.")
            else:
                with st.spinner("Uploading MP3..."):
                    success, msg, url = upload_to_tos(mp3_file, mp3_file.name)
                    if success:
                        st.success(msg)
                        st.code(url, language="text")
                        st.session_state['mp3_url'] = url
                    else:
                        st.error(f"Upload failed: {msg}")

with col2:
    st.subheader("2. Upload Video (MP4)")
    mp4_file = st.file_uploader("Choose an MP4 file", type=["mp4"])
    
    if mp4_file:
        st.video(mp4_file)
        if st.button("Upload MP4"):
            if not (ak and sk and bucket_name):
                st.error("Please configure AK, SK, and Bucket Name in the sidebar.")
            else:
                with st.spinner("Uploading MP4..."):
                    success, msg, url = upload_to_tos(mp4_file, mp4_file.name)
                    if success:
                        st.success(msg)
                        st.code(url, language="text")
                        st.session_state['mp4_url'] = url
                    else:
                        st.error(f"Upload failed: {msg}")

st.markdown("---")

st.subheader("3. Generate Lip Sync Video (Realman)")
st.info("This process uses the 'realman_change_lips' service and may take up to 10 minutes.")

video_url_input = st.text_input("Video URL (MP4)", value=st.session_state['mp4_url'])
audio_url_input = st.text_input("Audio URL (MP3)", value=st.session_state['mp3_url'])

if st.button("Generate Lip Sync Video"):
    if not (video_url_input and audio_url_input and ak and sk):
        st.error("Please ensure Video URL, Audio URL, AK, and SK are provided.")
    else:
        # Initialize VisualService
        visual_service = VisualService()
        visual_service.set_ak(ak)
        visual_service.set_sk(sk)
        visual_service.set_host("visual.volcengineapi.com")
        
        req_key = "realman_change_lips"
        
        submit_body = {
            "req_key": req_key,
            "url": video_url_input,
            "pure_audio_url": audio_url_input,
        }
        
        status_placeholder = st.empty()
        
        with st.spinner("Submitting task..."):
            try:
                submit_resp = visual_service.cv_submit_task(submit_body)
                if submit_resp and submit_resp.get("code") == 10000:
                    task_id = submit_resp["data"]["task_id"]
                    st.success(f"Task Submitted! Task ID: {task_id}")
                    
                    # Polling loop
                    start_time = time.time()
                    while True:
                        elapsed = int(time.time() - start_time)
                        status_placeholder.info(f"Generating... Time elapsed: {elapsed}s")
                        
                        query_body = {"req_key": req_key, "task_id": task_id}
                        try:
                            query_resp = visual_service.cv_get_result(query_body)
                            data = query_resp.get("data", {})
                            status = data.get("status")
                            
                            if status == "done":
                                status_placeholder.success(f"Generation Complete! (Time: {elapsed}s)")
                                
                                # Extract URL
                                final_url = None
                                if "resp_data" in data:
                                    try:
                                        resp_data_json = json.loads(data["resp_data"])
                                        if "url" in resp_data_json:
                                            final_url = resp_data_json['url']
                                    except:
                                        pass
                                
                                if final_url:
                                    st.video(final_url)
                                    st.success(f"Video URL: {final_url}")
                                    
                                    # Add Download Button
                                    try:
                                        with st.spinner("Preparing download button..."):
                                            # Download the file content to memory to create a proper download button
                                            r = requests.get(final_url)
                                            if r.status_code == 200:
                                                st.download_button(
                                                    label="Download Generated Video",
                                                    data=r.content,
                                                    file_name=f"lip_sync_output_{task_id}.mp4",
                                                    mime="video/mp4"
                                                )
                                            else:
                                                st.warning("Could not fetch video for download button.")
                                    except Exception as e:
                                        st.warning(f"Error preparing download button: {e}")
                                    
                                    # Also provide a direct link as backup
                                    st.markdown(f"**[Direct Link to Video]({final_url})**")
                                else:
                                    st.error("Could not retrieve video URL from response.")
                                break
                            
                            elif status in ["error", "fail", "not_found"]:
                                status_placeholder.error(f"Task Failed: {status}")
                                st.json(query_resp)
                                break
                                
                        except Exception as e:
                            st.error(f"Polling failed: {e}")
                            break
                        
                        time.sleep(5) # Poll every 5 seconds
                        
                else:
                    st.error(f"Submission Failed: {json.dumps(submit_resp)}")
            except Exception as e:
                st.error(f"Error: {str(e)}")

st.markdown("---")
st.info("Note: This demo uses the `tos` Python SDK and Volcengine Visual SDK.")
