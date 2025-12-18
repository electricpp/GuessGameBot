import discord
from discord.ext import commands
import random
import os

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Game state (simple, one game shared for the whole bot)
game_active = False
game_mode = None          # "numbers" or "words"
secret_value = None       # string: "1234" or "WORD"
secret_length = None      # 3–5

# ---------- Helpers ----------

def generate_number_secret():
    """
    Generate a 3–5 digit number as a string:
    - No 0 digit
    - No repeating digits
    """
    length = random.randint(3, 5)
    digits = random.sample("123456789", length)  # no 0, all unique[web:23]
    return "".join(digits)

def load_word_list():
    """
    Very small built‑in word list so the bot works without files.
    Only 3–5 letter, common-ish, no repeating letters.
    You can expand this list later or load from a file.[web:32]
    """
    words = [
        # 3-letter
        "cat", "dog", "man", "sun", "car", "pen",
        # 4-letter
        "game", "word", "plan", "time", "code", "play",
        # 5-letter
        "table", "plane", "chair", "light", "sound", "water",
    ]
    filtered = []
    for w in words:
        w = w.lower()
        if 3 <= len(w) <= 5 and len(set(w)) == len(w):
            filtered.append(w)
    return filtered

WORD_LIST = load_word_list()

def generate_word_secret():
    """Pick a random word from WORD_LIST."""
    if not WORD_LIST:
        return None
    return random.choice(WORD_LIST)

def check_guess_generic(secret: str, guess: str):
    """
    Generic scoring for both numbers and words:
    - a = count of characters that exist in secret (no double counting)
    - b = count of characters that are in correct position
    """
    a = 0  # matches anywhere
    b = 0  # correct position

    secret_chars = list(secret)
    guess_chars = list(guess)

    # First pass: count correct positions, and mark them used
    used_secret = [False] * len(secret_chars)
    used_guess = [False] * len(guess_chars)

    limit = min(len(secret_chars), len(guess_chars))
    for i in range(limit):
        if guess_chars[i] == secret_chars[i]:
            b += 1
            a += 1
            used_secret[i] = True
            used_guess[i] = True

    # Second pass: count correct chars in wrong positions (no double count)
    for i in range(len(guess_chars)):
        if used_guess[i]:
            continue
        for j in range(len(secret_chars)):
            if used_secret[j]:
                continue
            if guess_chars[i] == secret_chars[j]:
                a += 1
                used_secret[j] = True
                used_guess[i] = True
                break

    return a, b

def has_repeating_chars(s: str) -> bool:
    return len(set(s)) != len(s)

# ---------- Bot events & commands ----------

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")

@bot.command()
async def helpgame(ctx):
    """Show game help and commands."""
    await ctx.send(
        "**Game modes:**\n"
        "1) Numbers: `!start numbers`\n"
        "2) Words:   `!start words`\n\n"
        "**Guess:**\n"
        "- Numbers: `!guess 1234`\n"
        "- Words:   `!guess word`\n\n"
        "**Rules (numbers mode):**\n"
        "- Secret is 3–5 digits long, no 0, no repeating digits.\n"
        "- Your guess must be 3–5 digits, no 0, no repeating digits.\n"
        "- Result format: `O aN bP` if your guess length == secret length,\n"
        "  otherwise `X aN bP`.\n"
        "- a = digits existing in secret, b = digits in correct position.\n\n"
        "**Rules (words mode):**\n"
        "- Secret is a 3–5 letter English word, no repeated letters.\n"
        "- Guess must be 3–5 letters, no repeating letters.\n"
        "- Result format: `O aL bP` if guess length == secret length,\n"
        "  otherwise `X aL bP`.\n"
        "- a = letters existing in secret, b = letters in correct position."
    )

@bot.command()
async def start(ctx, mode: str = None):
    """
    Start a new game.
    Usage:
    - !start numbers
    - !start words
    """
    global game_active, game_mode, secret_value, secret_length

    if mode is None:
        await ctx.send("Please specify a mode: `!start numbers` or `!start words`.")
        return

    mode = mode.lower()
    if mode not in ["numbers", "words"]:
        await ctx.send("Invalid mode. Use `numbers` or `words`.")
        return

    # Start appropriate mode
    if mode == "numbers":
        secret_value = generate_number_secret()
        secret_length = len(secret_value)
        game_mode = "numbers"
        game_active = True
        await ctx.send(
            "🎮 Numbers mode started!\n"
            "- Secret is a 3–5 digit number.\n"
            "- No 0 in the number and no repeating digits.\n"
            "Guess using `!guess 1234`."
        )
    elif mode == "words":
        secret_value = generate_word_secret()
        if secret_value is None:
            await ctx.send("Word list is empty. Cannot start words mode right now.")
            return
        secret_length = len(secret_value)
        game_mode = "words"
        game_active = True
        await ctx.send(
            "🎮 Words mode started!\n"
            "- Secret is a 3–5 letter common word.\n"
            "- No repeating letters.\n"
            "Guess using `!guess word`."
        )

@bot.command()
async def stop(ctx):
    """Stop the current game."""
    global game_active, game_mode, secret_value, secret_length
    if not game_active:
        await ctx.send("❌ No game is currently running.")
        return
    game_active = False
    mode = game_mode
    game_mode = None
    secret_value = None
    secret_length = None
    await ctx.send(f"🛑 {mode.capitalize()} game stopped.")

@bot.command()
async def guess(ctx, *, user_guess: str):
    global game_active, game_mode, secret_value, secret_length

    if not game_active or game_mode is None or secret_value is None:
        await ctx.send("❌ No game running. Start one with `!start numbers` or `!start words`.")
        return

    user_guess = user_guess.strip()

    # ---- Numbers mode ----
    if game_mode == "numbers":
        if not user_guess.isdigit():
            await ctx.send("⚠️ Numbers mode: guess must be **digits only**.")
            return

        if "0" in user_guess:
            await ctx.send("⚠️ Numbers mode: guess must **not contain 0**.")
            return

        if not (3 <= len(user_guess) <= 5):
            await ctx.send("⚠️ Numbers mode: guess length must be **3 to 5 digits**.")
            return

        if has_repeating_chars(user_guess):
            await ctx.send("⚠️ Numbers mode: guess must **not contain repeating digits**. This guess does not count.")
            return

        a, b = check_guess_generic(secret_value, user_guess)

        # Decide O or X based on length match
        prefix = "O" if len(user_guess) == secret_length else "X"

        if user_guess == secret_value:
            await ctx.send(
                f"🏆 {ctx.author.mention} WON!\n"
                f"Correct number: **{secret_value}**\n"
                f"Result: **{prefix} {a}N {b}P** 🎉"
            )
            game_active = False
            game_mode = None
            secret_value = None
            secret_length = None
        else:
            await ctx.send(f"Result: **{prefix} {a}N {b}P**")

    # ---- Words mode ----
    elif game_mode == "words":
        if not user_guess.isalpha():
            await ctx.send("⚠️ Words mode: guess must be **letters only**.")
            return

        user_guess = user_guess.lower()

        if not (3 <= len(user_guess) <= 5):
            await ctx.send("⚠️ Words mode: guess length must be **3 to 5 letters**.")
            return

        if has_repeating_chars(user_guess):
            await ctx.send("⚠️ Words mode: guess must **not contain repeating letters**. This guess does not count.")
            return

        a, b = check_guess_generic(secret_value, user_guess)

        prefix = "O" if len(user_guess) == secret_length else "X"

        if user_guess == secret_value:
            await ctx.send(
                f"🏆 {ctx.author.mention} WON!\n"
                f"Correct word: **{secret_value}**\n"
                f"Result: **{prefix} {a}L {b}P** 🎉"
            )
            game_active = False
            game_mode = None
            secret_value = None
            secret_length = None
        else:
            await ctx.send(f"Result: **{prefix} {a}L {b}P**")

# -------------- Run bot --------------
bot.run(os.getenv("TOKEN"))