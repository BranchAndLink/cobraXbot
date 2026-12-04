import logging
import discord
from discord.ext import commands
from deep_translator import MyMemoryTranslator
from langdetect import detect

# Set up logging for translation errors
logger = logging.getLogger("discord.translation")
logger.setLevel(logging.ERROR)
handler = logging.FileHandler(filename="translation_errors.log", encoding="utf-8", mode="a")
handler.setFormatter(logging.Formatter("%(asctime)s:%(levelname)s:%(name)s: %(message)s"))
logger.addHandler(handler)

# Converter map mapping short codes (keys) to the full language names (values) that MyMemoryTranslator expects
MYMEMORY_CONVERTER_MAP = {
    'az': 'azerbaijani', 'en': 'english', 'es': 'spanish', 'fr': 'french', 'de': 'german',
    'zh-cn': 'chinese simplified', 'zh-tw': 'chinese traditional', 'ja': 'japanese', 'ko': 'korean',
    'ar': 'arabic', 'ru': 'russian', 'pt': 'portuguese', 'it': 'italian', 'hi': 'hindi',
    'tr': 'turkish', 'nl': 'dutch', 'pl': 'polish', 'uk': 'ukrainian', 'vi': 'vietnamese',
    'id': 'indonesian', 'fa': 'persian', 'el': 'greek', 'sv': 'swedish', 'cs': 'czech',
    'ro': 'romanian', 'hu': 'hungarian', 'tl': 'tagalog', 'he': 'hebrew', 'jw': 'javanese',
    'kk': 'kazakh', 'ky': 'kyrgyz', 'la': 'latin', 'mg': 'malagasy', 'ms': 'malay',
    'mt': 'maltese', 'mi': 'maori', 'mr': 'marathi', 'mn': 'mongolian', 'my': 'myanmar',
    'ne': 'nepali', 'no': 'norwegian', 'or': 'odia', 'ps': 'pashto', 'pa': 'punjabi',
    'sm': 'samoan', 'gd': 'scots gaelic', 'sr': 'serbian', 'st': 'sesotho', 'sn': 'shona',
    'sd': 'sindhi', 'si': 'sinhala', 'sk': 'slovak', 'sl': 'slovenian', 'so': 'somali',
    'su': 'sundanese', 'sw': 'swahili', 'tg': 'tajik', 'ta': 'tamil', 'tt': 'tatar',
    'te': 'telugu', 'th': 'thai', 'tk': 'turkmen', 'ur': 'urdu', 'ug': 'uyghur',
    'uz': 'uzbek', 'cy': 'welsh', 'xh': 'xhosa', 'yi': 'yiddish', 'yo': 'yoruba', 'zu': 'zu',
    'af': 'afrikaans', 'sq': 'albanian', 'am': 'amharic', 'hy': 'armenian', 'eu': 'basque',
    'be': 'belarusian', 'bn': 'bengali', 'bs': 'bosnian', 'bg': 'bulgarian', 'ca': 'catalan',
    'ceb': 'cebuano', 'ny': 'chichewa', 'co': 'corsican', 'hr': 'croatian', 'da': 'danish',
    'eo': 'esperanto', 'et': 'estonian', 'fi': 'finnish', 'fy': 'frisian', 'gl': 'galician',
    'ka': 'georgian', 'gu': 'gujarati', 'ht': 'haitian creole', 'ha': 'hausa', 'haw': 'hawaiian',
    'hmn': 'hmong', 'is': 'icelandic', 'ig': 'igbo', 'ga': 'irish', 'kn': 'kannada',
    'km': 'khmer', 'rw': 'kinyarwanda', 'ku': 'kurdish', 'lo': 'lao', 'lv': 'latvian',
    'lt': 'lithuanian', 'lb': 'luxembourgish', 'mk': 'macedonian', 'ml': 'malayalam'
}

POPULAR_LANGUAGES = [
    'az', 'en', 'es', 'fr', 'de', 'zh-cn', 'ja', 'ko', 'ar', 'ru', 'pt', 
    'it', 'hi', 'tr', 'nl', 'pl', 'uk', 'vi', 'id', 'fa', 'el', 
    'sv', 'cs', 'ro', 'hu'
]

def get_full_language_name(code_or_name: str) -> str:
    cleaned = code_or_name.lower().strip()
    if cleaned in MYMEMORY_CONVERTER_MAP:
        return MYMEMORY_CONVERTER_MAP[cleaned]
    if cleaned in MYMEMORY_CONVERTER_MAP.values():
        return cleaned
    return cleaned

def split_text_into_chunks(text: str, max_length: int = 500) -> list[str]:
    """Splits text by newlines and squashes chunks so that none exceed max_length."""
    if not text:
        return []
    
    lines = text.split('\n')
    chunks = []
    current_chunk = ""

    for line in lines:
        while len(line) > max_length:
            if current_chunk:
                chunks.append(current_chunk)
                current_chunk = ""
            chunks.append(line[:max_length])
            line = line[max_length:]

        candidate = f"{current_chunk}\n{line}" if current_chunk else line
        if len(candidate) <= max_length:
            current_chunk = candidate
        else:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = line

    if current_chunk:
        chunks.append(current_chunk)

    return chunks

class LanguageSelectView(discord.ui.View):
    def __init__(self, message: discord.Message):
        super().__init__(timeout=60)
        self.message = message
        
        options = [
            discord.SelectOption(
                label=MYMEMORY_CONVERTER_MAP[lang].title(), 
                value=MYMEMORY_CONVERTER_MAP[lang]
            )
            for lang in POPULAR_LANGUAGES if lang in MYMEMORY_CONVERTER_MAP
        ]
        
        self.select_self = discord.ui.Select(
            placeholder="Translate for yourself...",
            min_values=1,
            max_values=1,
            options=options,
            row=0
        )
        self.select_self.callback = self.select_self_callback
        self.add_item(self.select_self)

        self.select_everyone = discord.ui.Select(
            placeholder="Translate for everyone (as bot)...",
            min_values=1,
            max_values=1,
            options=options,
            row=1
        )
        self.select_everyone.callback = self.select_everyone_callback
        self.add_item(self.select_everyone)

    async def select_self_callback(self, interaction: discord.Interaction):
        target_lang_name = self.select_self.values[0]
        text_to_translate = self.message.content.strip()
        
        try:
            chunks = split_text_into_chunks(text_to_translate, max_length=500)
            
            try:
                detected_source_code = detect(text_to_translate)
            except Exception as det_err:
                logger.warning(f"Language detection failed: {det_err}")
                detected_source_code = 'en'
            
            source_lang_name = get_full_language_name(detected_source_code)
            translator = MyMemoryTranslator(source=source_lang_name, target=target_lang_name)

            author_name = self.message.author.global_name or self.message.author.name
            header = f"**{author_name}** (translated to `{target_lang_name}` for you):"
            
            translated_chunks = []
            for chunk in chunks:
                if not chunk.strip():
                    translated_chunks.append("")
                    continue
                translated_chunks.append(translator.translate(chunk))
            
            if not translated_chunks:
                await interaction.response.edit_message(content="No text to translate.", view=None)
                return

            # Edit the original message with the header and first chunk
            first_content = f"{header}\n{translated_chunks[0]}"
            await interaction.response.edit_message(content=first_content, view=None)

            # Send remaining chunks as follow-up messages
            for tc in translated_chunks[1:]:
                await interaction.followup.send(tc if tc else "\u200b")
        except Exception as e:
            logger.error(f"Translation Error [Target: {target_lang_name}]: {e}", exc_info=True)
            if not interaction.response.is_done():
                await interaction.response.edit_message(content="An error occurred while translating. It has been logged.", view=None)

    async def select_everyone_callback(self, interaction: discord.Interaction):
        target_lang_name = self.select_everyone.values[0]
        text_to_translate = self.message.content.strip()
        
        permissions = interaction.channel.permissions_for(interaction.guild.me)
        if not permissions.send_messages:
            await interaction.response.edit_message(content="Error: I am missing permissions to send messages in this channel.", view=None)
            return
        
        try:
            chunks = split_text_into_chunks(text_to_translate, max_length=500)
            
            try:
                detected_source_code = detect(text_to_translate)
            except Exception as det_err:
                logger.warning(f"Language detection failed: {det_err}")
                detected_source_code = 'en'
            
            source_lang_name = get_full_language_name(detected_source_code)
            translator = MyMemoryTranslator(source=source_lang_name, target=target_lang_name)

            # Post each chunk as a separate message individually
            for chunk in chunks:
                if not chunk.strip():
                    await interaction.channel.send("")
                    continue
                translated_chunk = translator.translate(chunk)
                await interaction.channel.send(translated_chunk)
                
            await interaction.response.edit_message(content="Translation posted for everyone by chunks!", view=None)
        except discord.Forbidden as forbidden_err:
            logger.error(f"Forbidden Error (Missing Permissions) [Target: {target_lang_name}]: {forbidden_err}", exc_info=True)
            await interaction.response.edit_message(content="Error: Missing permissions to send messages in this channel.", view=None)
        except Exception as e:
            logger.error(f"Translation Error [Target: {target_lang_name}]: {e}", exc_info=True)
            await interaction.response.edit_message(content="An error occurred while translating. It has been logged.", view=None)

class TranslationCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        
        self.ctx_menu = discord.app_commands.ContextMenu(
            name='Translate Message',
            callback=self.translate_context_menu,
        )
        self.bot.tree.add_command(self.ctx_menu)

    async def cog_unload(self) -> None:
        self.bot.tree.remove_command(self.ctx_menu.name, type=self.ctx_menu.type)

    def get_language_name(self, query: str):
        query_lower = query.lower().strip()
        
        if query_lower in MYMEMORY_CONVERTER_MAP:
            return MYMEMORY_CONVERTER_MAP[query_lower]
        
        for code, name in MYMEMORY_CONVERTER_MAP.items():
            if name == query_lower:
                return name
                
        return None

    async def language_autocomplete(self, interaction: discord.Interaction, current: str) -> list[discord.app_commands.Choice[str]]:
        current_lower = current.lower()
        
        matching = [
            code for code, name in MYMEMORY_CONVERTER_MAP.items() 
            if current_lower in code or current_lower in name
        ]
        
        matching.sort(key=lambda x: (x not in POPULAR_LANGUAGES, x))
        
        choices = [
            discord.app_commands.Choice(
                name=f"{MYMEMORY_CONVERTER_MAP[code].title()} ({code})", 
                value=MYMEMORY_CONVERTER_MAP[code]
            )
            for code in matching[:25]
        ]
        return choices

    @discord.app_commands.command(name="translate", description="Translate custom text into another language.")
    @discord.app_commands.describe(
        language="The target language code or name (e.g. az, en, azerbaijani)",
        text="Custom text to translate",
        as_bot="Whether the bot should send the translation as its own message instead of a standard reply"
    )
    @discord.app_commands.autocomplete(language=language_autocomplete)
    async def translate(
        self, 
        interaction: discord.Interaction, 
        language: str, 
        text: str, 
        as_bot: bool = False
    ):
        cleaned_text = text.strip()
        target_name = self.get_language_name(language)
        if not target_name:
            await interaction.response.send_message(f"Unsupported language or code: `{language}`", ephemeral=True)
            return

        if as_bot:
            permissions = interaction.channel.permissions_for(interaction.guild.me)
            if not permissions.send_messages:
                await interaction.response.send_message("Error: I am missing permissions to send messages in this channel.", ephemeral=True)
                return

        try:
            chunks = split_text_into_chunks(cleaned_text, max_length=500)
            
            try:
                detected_source_code = detect(cleaned_text)
            except Exception as det_err:
                logger.warning(f"Language detection failed: {det_err}")
                detected_source_code = 'en'

            source_lang_name = get_full_language_name(detected_source_code)
            translator = MyMemoryTranslator(source=source_lang_name, target=target_name)

            if as_bot:
                await interaction.response.send_message("Translation posted!", ephemeral=True)
                for chunk in chunks:
                    if not chunk.strip():
                        await interaction.channel.send("")
                        continue
                    translated_chunk = translator.translate(chunk)
                    await interaction.channel.send(translated_chunk)
            else:
                translated_chunks = []
                for chunk in chunks:
                    if not chunk.strip():
                        translated_chunks.append("")
                        continue
                    translated_chunks.append(translator.translate(chunk))

                if not translated_chunks:
                    await interaction.response.send_message("No text to translate.", ephemeral=True)
                    return

                header = f"**{interaction.user.global_name or interaction.user.name}** (translated to `{target_name}`):"
                first_content = f"{header}\n{translated_chunks[0]}"
                await interaction.response.send_message(first_content)

                for tc in translated_chunks[1:]:
                    await interaction.followup.send(tc if tc else "\u200b")
        except discord.Forbidden as forbidden_err:
            logger.error(f"Forbidden Error (Missing Permissions) [Target: {target_name}]: {forbidden_err}", exc_info=True)
            if not interaction.response.is_done():
                await interaction.response.send_message("Error: Missing permissions to send messages in this channel.", ephemeral=True)
        except Exception as e:
            logger.error(f"Translation Error [Target: {target_name}]: {e}", exc_info=True)
            if not interaction.response.is_done():
                await interaction.response.send_message("An error occurred while translating. It has been logged.", ephemeral=True)

    async def translate_context_menu(self, interaction: discord.Interaction, message: discord.Message):
        if not message.content:
            await interaction.response.send_message("This message has no text content to translate.", ephemeral=True)
            return

        view = LanguageSelectView(message)
        await interaction.response.send_message("Choose how you would like to translate this message:", view=view, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(TranslationCog(bot))
