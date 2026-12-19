"""Cog giải trí vui nhộn tiếng Việt (không dùng embed) cho bot Quán Trà."""

import datetime
import hashlib
import random
from typing import Optional

import discord
from discord.ext import commands


def _bar(pct: int, length: int = 12) -> str:
    pct = max(0, min(100, int(pct)))
    filled = round((pct / 100) * length)
    return "█" * filled + "░" * (length - filled)


def _daily_seed(*parts: object) -> random.Random:
    today = datetime.date.today().isoformat()
    raw = "|".join([today, *(str(p) for p in parts)])
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return random.Random(int(digest[:12], 16))


ROAST_LINES = [
    "{target} ơi, mạng lag hay do bạn nghĩ hơi chậm thế?",
    "Pin điện thoại {target} chắc còn nhiều hơn năng lượng sống hôm nay.",
    "{target} đi thi chắc giám thị phải phát thêm gối cho ngủ ngon.",
    "Nếu lười là môn Olympic thì {target} cầm sẵn huy chương vàng rồi.",
    "AI đọc tin nhắn của {target} xong cũng xin nghỉ phép 3 ngày.",
    "{target} mở app học bài 2 phút rồi tự thưởng cho mình 3 tiếng lướt mạng.",
    "Gương kia ngự ở trên tường, hỏi ai ngủ nướng đến trưa? Là {target}.",
    "{target} gõ nhanh như gió, mỗi tội hay gõ nhầm chính tả thôi.",
]

BOI_ANSWERS = [
    "Chắc chắn luôn!",
    "Tỉ lệ thành công cao ngất ngưởng.",
    "Vũ trụ đang gật đầu đó.",
    "Làm đi, không thử sao biết!",
    "Khả năng cao là có, nhưng đừng chủ quan.",
    "Hên xui 50/50, tung đồng xu đi.",
    "Chưa rõ đâu, hỏi lại sau khi uống nước nhé.",
    "Tín hiệu yếu quá, thử lại lúc khác nha.",
    "Khó đấy, nên cân nhắc kỹ lại.",
    "Quả cầu bảo: thôi đi ngủ cho khỏe.",
    "Không nha, đừng cố chấp kẻo tiếc.",
]

CHALLENGES = [
    "Gửi một tin nhắn chỉ toàn emoji để tả tâm trạng lúc này.",
    "Đổi trạng thái Discord thành một câu thật vô tri trong 10 phút.",
    "Khen người vừa nhắn tin gần nhất trong kênh một câu thật lòng.",
    "Uống một ngụm nước ngay lập tức rồi báo cáo `đã uống`.",
    "Gửi bài hát bạn đang nghiện nhất dạo này.",
    "Tả món ăn yêu thích mà không được nhắc tên món đó.",
    "Nhắn `chúc cả nhà buổi tối vui vẻ` (hoặc buổi sáng) theo phong cách tổng tài.",
    "Cắm sạc điện thoại nếu pin dưới 50% rồi mới được lướt tiếp.",
    "Kể 1 điều nhỏ xíu làm bạn thấy vui hôm nay.",
    "Dùng đúng 3 từ để tự nhận xét bản thân.",
]

SHIP_COMMENTS = [
    (0, 20, "Hai cực cùng dấu — gặp nhau là đẩy nhau văng xa 3 mét."),
    (21, 40, "Làm bạn nhậu trà sữa thì hợp, tiến xa hơn thì hơi khó."),
    (41, 60, "Cũng có tia lửa đó, nhưng cần thêm vài kèo đi chơi mới rõ."),
    (61, 80, "Hợp cạ phết! Nói chuyện chắc tới sáng chưa hết."),
    (81, 95, "Đẹp đôi quá trời, đặt tên nhóm chat chung được rồi."),
    (96, 100, "Định mệnh sắp đặt rồi, phát thiệp mời đi thôi!"),
]

LUCK_ADVICE = [
    (0, 25, "Tránh xa mấy kèo gacha, nay giữ tiền là thượng sách.", "Đi ngủ sớm, uống nhiều nước."),
    (26, 55, "Bình ổn, làm việc quen tay là ngon lành.", "Hoàn thành 1 việc nhỏ đang tồn đọng."),
    (56, 80, "Nhân phẩm sáng sủa, dễ gặp chuyện vui bất ngờ.", "Chủ động nhắn tin cho người mình quý."),
    (81, 100, "Đỉnh nóc kịch trần! Nay làm gì cũng dễ trôi.", "Thử ngay điều bạn đang phân vân bấy lâu."),
]

TROLL_SCRIPTS = [
    "⚠️ **Cảnh báo:** Hệ thống phát hiện {target} đã xem điện thoại quá giờ quy định!\n||Đùa thôi, nhưng nhớ chớp mắt đi nha 👀||",
    "📡 **Đang quét não bộ {target}...**\n`[██████████]` 100%\nKết quả: **70% trà sữa, 25% buồn ngủ, 5% học bài.**",
    "🔔 **Tin nóng:** {target} vừa trúng giải nhất... *cuộc thi nhắn tin dạo trong server!*\nPhần thưởng: một tràng pháo tay 👏",
    "🛠️ **Thông báo bảo trì:** Tài khoản {target} sẽ tự động... đi uống nước trong 5 phút tới.\n||Không làm là bot giận đó 😆||",
]


class RoastView(discord.ui.View):
    def __init__(self, target_mention: str):
        super().__init__(timeout=60)
        self.target_mention = target_mention

    @discord.ui.button(label="Khịa tiếp", emoji="🔄", style=discord.ButtonStyle.primary)
    async def again(self, interaction: discord.Interaction, button: discord.ui.Button):
        line = random.choice(ROAST_LINES).format(target=self.target_mention)
        await interaction.response.edit_message(content=f"🔥 {line}", view=self)


class ChallengeView(discord.ui.View):
    def __init__(self, author: discord.abc.User):
        super().__init__(timeout=90)
        self.author = author

    @discord.ui.button(label="Nhận kèo", emoji="✅", style=discord.ButtonStyle.success)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(view=self)
        await interaction.followup.send(f"🎉 {interaction.user.mention} đã nhận kèo! Cả nhà làm chứng nhé.")

    @discord.ui.button(label="Đổi kèo khác", emoji="🎲", style=discord.ButtonStyle.secondary)
    async def reroll(self, interaction: discord.Interaction, button: discord.ui.Button):
        text = (
            f"🎲 **Thử thách cho {self.author.display_name}:**\n"
            f"{random.choice(CHALLENGES)}"
        )
        await interaction.response.edit_message(content=text, view=self)


class FunExtra(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="ship", aliases=["ghepdoi"])
    async def ship(
        self,
        ctx: commands.Context,
        user1: Optional[discord.Member] = None,
        user2: Optional[discord.Member] = None,
    ):
        """Đo độ hợp nhau giữa hai người (cố định theo ngày)."""
        if user1 is None and user2 is None:
            members = [m for m in ctx.guild.members if not m.bot] if ctx.guild else []
            if len(members) >= 2:
                u1 = ctx.author
                others = [m for m in members if m.id != ctx.author.id]
                u2 = random.choice(others)
            else:
                return await ctx.send("Tag ít nhất 1 người để ghép đôi nha: `t!ship @ai_đó`")
        elif user2 is None:
            u1, u2 = ctx.author, user1
        else:
            u1, u2 = user1, user2

        ids = sorted([u1.id, u2.id])
        rng = _daily_seed("ship", ids[0], ids[1])
        pct = rng.randint(0, 100)
        comment = next(msg for lo, hi, msg in SHIP_COMMENTS if lo <= pct <= hi)
        heart = "💖" if pct >= 80 else ("💛" if pct >= 50 else "💔")

        await ctx.send(
            f"{heart} **{u1.display_name}** × **{u2.display_name}**\n"
            f"`{_bar(pct, 14)}` **{pct}%**\n"
            f"{comment}"
        )

    @commands.command(name="roast", aliases=["khia", "treu"])
    async def roast(self, ctx: commands.Context, target: Optional[discord.Member] = None):
        """Khịa vui nhẹ nhàng một người (hoặc chính bạn)."""
        member = target or ctx.author
        line = random.choice(ROAST_LINES).format(target=member.mention)
        await ctx.send(f"🔥 {line}", view=RoastView(member.mention))

    @commands.command(name="boi", aliases=["8ball"])
    async def boi(self, ctx: commands.Context, *, question: str = ""):
        """Quả cầu tiên tri tiếng Việt cho câu hỏi có/không."""
        if not question.strip():
            return await ctx.send("Hỏi gì đó đi chứ! Ví dụ: `t!boi hôm nay có nên uống trà sữa không?`")
        answer = random.choice(BOI_ANSWERS)
        await ctx.send(f"🔮 **Hỏi:** {question[:300]}\n**Phán:** {answer}")

    @commands.command(name="nhanpham", aliases=["mayman"])
    async def nhanpham(self, ctx: commands.Context, target: Optional[discord.Member] = None):
        """Đo chỉ số nhân phẩm hôm nay (cố định theo ngày)."""
        member = target or ctx.author
        rng = _daily_seed("luck", member.id)
        pct = rng.randint(0, 100)
        status_txt, tip = next((s, t) for lo, hi, s, t in LUCK_ADVICE if lo <= pct <= hi)

        await ctx.send(
            f"🍀 **Nhân phẩm hôm nay • {member.display_name}**\n"
            f"`{_bar(pct, 14)}` **{pct}%**\n"
            f"{status_txt}\n"
            f"-# Nên làm: {tip}"
        )

    @commands.command(name="thach", aliases=["thuthach"])
    async def thach(self, ctx: commands.Context):
        """Nhận một thử thách vui ngẫu nhiên kèm nút bấm."""
        text = (
            f"🎲 **Thử thách cho {ctx.author.display_name}:**\n"
            f"{random.choice(CHALLENGES)}"
        )
        await ctx.send(text, view=ChallengeView(ctx.author))

    @commands.command(name="troll")
    async def troll(self, ctx: commands.Context, target: Optional[discord.Member] = None):
        """Gửi một thông báo troll vô hại cho vui."""
        member = target or ctx.author
        text = random.choice(TROLL_SCRIPTS).format(target=member.mention)
        await ctx.send(text)


async def setup(bot: commands.Bot):
    await bot.add_cog(FunExtra(bot))
