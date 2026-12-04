import os
import time
import json
import asyncio
import logging
import subprocess
import shutil
import zipfile
import opuslib
import discord
from discord import app_commands
from discord.ext import commands
from discord.ext import voice_recv

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("VoiceRecord")

MAX_FILE_SIZE = 7.5 * 1024 * 1024  # 7.5 MB safe limit for Discord uploads
SILENCE_TIMEOUT = 0.8

class UtteranceUserTracker:
    def __init__(self, out_dir: str, user_id: int, safe_name: str, session_start_time: float):
        self.out_dir = out_dir
        self.user_id = user_id
        self.safe_name = safe_name
        self.session_start_time = session_start_time
        
        self.segment_index = 1
        self.proc = None
        self.seg_start_time = None
        self.last_packet_time = 0
        self.utterances = []

        try:
            self.decoder = opuslib.Decoder(16000, 1)
        except Exception as e:
            logger.error(f"Failed to initialize decoder for {safe_name}: {e}")
            self.decoder = None

    def _start_new_segment(self, current_time: float):
        self._close_current_segment()
        
        self.seg_start_time = current_time - self.session_start_time
        filename = os.path.join(self.out_dir, f"{self.user_id}_{self.safe_name}_seg{self.segment_index}.opus")
        
        cmd = [
            'ffmpeg', '-y',
            '-f', 's16le',
            '-ar', '16000',
            '-ac', '1',
            '-i', 'pipe:0',
            '-c:a', 'libopus',
            '-b:a', '32k',
            filename
        ]
        try:
            self.proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        except Exception as e:
            logger.error(f"Failed to start FFmpeg for segment: {e}")
            self.proc = None

    def _close_current_segment(self):
        if self.proc:
            try:
                if self.proc.stdin:
                    self.proc.stdin.close()
                self.proc.wait(timeout=5)
            except Exception:
                pass
            
            seg_end_time = self.last_packet_time - self.session_start_time
            filename = f"{self.user_id}_{self.safe_name}_seg{self.segment_index}.opus"
            
            self.utterances.append({
                "segment": self.segment_index,
                "filename": filename,
                "start": round(self.seg_start_time, 3),
                "end": round(seg_end_time, 3)
            })
            
            self.segment_index += 1
            self.proc = None

    def write_packet(self, packet):
        if not self.decoder:
            return

        try:
            payload = getattr(packet, 'payload', None) or getattr(packet, 'opus', None)
            if not payload and hasattr(packet, 'packet'):
                payload = packet.packet

            if isinstance(payload, bytes) and len(payload) > 0:
                pcm = self.decoder.decode(payload, 960)
                if pcm:
                    now = time.time()
                    if self.proc is None or (now - self.last_packet_time) > SILENCE_TIMEOUT:
                        self._start_new_segment(now)

                    if self.proc and self.proc.stdin:
                        self.proc.stdin.write(pcm)
                        self.last_packet_time = now
        except Exception as e:
            logger.debug(f"Skipped packet for {self.safe_name}: {e}")

    def close(self):
        self._close_current_segment()
        return {
            "user_id": self.user_id,
            "username": self.safe_name,
            "utterances": self.utterances
        }

class UtteranceSink(voice_recv.AudioSink):
    def __init__(self, out_dir: str, session_start_time: float):
        super().__init__()
        self.out_dir = out_dir
        self.session_start_time = session_start_time
        self.trackers = {}

    def wants_opus(self) -> bool:
        return True

    def write(self, user, data):
        if not user:
            return
        try:
            if user.id not in self.trackers:
                safe_name = "".join(c for c in user.name if c.isalnum() or c in ('_', '-'))
                self.trackers[user.id] = UtteranceUserTracker(self.out_dir, user.id, safe_name, self.session_start_time)
            self.trackers[user.id].write_packet(data)
        except Exception as e:
            logger.error(f"Error handling packet: {e}")

    def cleanup(self):
        metadata = []
        for tracker in self.trackers.values():
            meta = tracker.close()
            if meta["utterances"]:
                metadata.append(meta)
        
        meta_path = os.path.join(self.out_dir, "transcript_timing.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=4)
        
        self.trackers.clear()

class VoiceRecord(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.output_dirs = {}
        self.sinks = {}
        self.session_starts = {}

    @app_commands.command(name="start_record", description="Start utterance-segmented speech recording")
    async def start_record(self, interaction: discord.Interaction):
        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)

        if not interaction.user.voice:
            return await interaction.followup.send("Join a voice channel first.", ephemeral=True)

        if interaction.guild.voice_client:
            return await interaction.followup.send("Already connected to a voice channel.", ephemeral=True)

        date_str = time.strftime("%Y-%m-%d_%H-%M-%S")
        out_dir = os.path.join("recordings", date_str)
        os.makedirs(out_dir, exist_ok=True)

        session_start_epoch = time.time()
        self.session_starts[interaction.guild_id] = session_start_epoch

        try:
            vc = await asyncio.wait_for(
                interaction.user.voice.channel.connect(cls=voice_recv.VoiceRecvClient),
                timeout=15.0
            )
            await interaction.guild.change_voice_state(channel=interaction.user.voice.channel, self_deaf=False)

            vc.output_dir = out_dir
            self.output_dirs[interaction.guild_id] = out_dir

            sink = UtteranceSink(out_dir, session_start_epoch)
            self.sinks[interaction.guild_id] = sink

            vc.listen(sink)
            await interaction.followup.send(f"Utterance-segmented recording started in **{interaction.user.voice.channel.name}** → `{out_dir}/`")
        except Exception as e:
            await interaction.followup.send(f"Failed to start recording: {e}", ephemeral=True)

    @app_commands.command(name="stop_record", description="Stop recording and generate timing manifest json")
    async def stop_record(self, interaction: discord.Interaction):
        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)

        vc = interaction.guild.voice_client
        if not vc:
            return await interaction.followup.send("Not connected to a voice channel.", ephemeral=True)

        out_dir = self.output_dirs.pop(interaction.guild_id, getattr(vc, "output_dir", None))
        self.sinks.pop(interaction.guild_id, None)
        self.session_starts.pop(interaction.guild_id, None)

        await vc.disconnect()

        if out_dir and os.path.exists(out_dir):
            await interaction.followup.send(f"Recording stopped. Utterance files and `transcript_timing.json` saved in: `{out_dir}`")
        else:
            await interaction.followup.send("Recording stopped and disconnected.")

    async def session_autocomplete(self, interaction: discord.Interaction, current: str):
        base = "recordings"
        if not os.path.exists(base):
            return []
        subdirs = sorted([d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))], reverse=True)
        return [app_commands.Choice(name=d, value=d) for d in subdirs if current.lower() in d.lower()][:25]

    @app_commands.command(name="sample_record", description="Automatically send all recorded zip parts in batches until finished")
    @app_commands.autocomplete(session=session_autocomplete)
    @app_commands.describe(session="The session folder name")
    async def sample_record(self, interaction: discord.Interaction, session: str = None):
        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)

        base = "recordings"
        if not os.path.exists(base):
            return await interaction.followup.send("No recordings found.", ephemeral=True)

        if not session:
            subdirs = [d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))]
            if not subdirs:
                return await interaction.followup.send("No sessions available.", ephemeral=True)
            session = max(subdirs, key=lambda d: os.path.getmtime(os.path.join(base, d)))

        path = os.path.join(base, session)
        if not os.path.exists(path) or not os.path.isdir(path):
            return await interaction.followup.send("Session path does not exist.", ephemeral=True)

        files = []
        for root, _, filenames in os.walk(path):
            for filename in filenames:
                files.append(os.path.join(root, filename))
        files.sort(key=lambda x: (0 if "transcript_timing.json" in x else 1, x))

        if not files:
            return await interaction.followup.send("No files found in that session.", ephemeral=True)

        base_zip_prefix = os.path.join(base, session)
        part_index = 1
        
        if not any(f.startswith(f"{session}_part") and f.endswith(".zip") for f in os.listdir(base)):
            current_zip_path = f"{base_zip_prefix}_part{part_index}.zip"
            zf = zipfile.ZipFile(current_zip_path, 'w', zipfile.ZIP_DEFLATED)
            current_size = 0

            for file in files:
                file_size = os.path.getsize(file)
                if current_size + file_size > MAX_FILE_SIZE and len(zf.namelist()) > 0:
                    zf.close()
                    part_index += 1
                    current_zip_path = f"{base_zip_prefix}_part{part_index}.zip"
                    zf = zipfile.ZipFile(current_zip_path, 'w', zipfile.ZIP_DEFLATED)
                    current_size = 0
                
                zf.write(file, os.path.basename(file))
                current_size += file_size
            zf.close()

        all_zips = sorted([os.path.join(base, f) for f in os.listdir(base) if f.startswith(f"{session}_part") and f.endswith(".zip")])
        
        if not all_zips:
            return await interaction.followup.send("Failed to locate or generate zip parts.", ephemeral=True)

        chunk_size = 5
        pages = [all_zips[i:i + chunk_size] for i in range(0, len(all_zips), chunk_size)]

        for i, batch in enumerate(pages, 1):
            discord_files = [discord.File(z) for z in batch]
            await interaction.followup.send(
                f"Session **{session}** — Zip Parts batch **{i}** of **{len(pages)}**:",
                files=discord_files
            )

    @app_commands.command(name="delete_record", description="Delete a recorded session folder and its zip parts")
    @app_commands.autocomplete(session=session_autocomplete)
    async def delete_record(self, interaction: discord.Interaction, session: str):
        base = "recordings"
        path = os.path.join(base, session)
        if not os.path.exists(path) or not os.path.isdir(path):
            return await interaction.response.send_message("Session folder not found.", ephemeral=True)
        
        try:
            shutil.rmtree(path)
            for f in os.listdir(base):
                if f.startswith(session) and f.endswith(".zip"):
                    os.remove(os.path.join(base, f))
            await interaction.response.send_message(f"Successfully deleted recording session: **{session}**", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"Failed to delete session folder: {e}", ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(VoiceRecord(bot))
