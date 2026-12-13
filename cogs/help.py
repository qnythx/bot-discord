import discord
from discord.ext import commands

OWNER_ID = 1278867909229285448
SUPPORT_URL = "https://discord.gg/bF66fabeCU"


def cmd(name, usage, desc, aliases=None, perm=None):
    return {"name": name, "usage": usage, "desc": desc, "aliases": aliases or [], "perm": perm}


# Mỗi danh mục: tên gọi khác, tiêu đề, màu, mô tả, các nhóm lệnh (tiêu đề nhóm, danh sách lệnh)
CATEGORIES = {
    "ai": {
        "names": ["ai"],
        "icon": "🤖",
        "title": "Trò Chuyện Cùng AI (Gemini)",
        "color": "blue",
        "text": (
            "Bot hỗ trợ trả lời tự động bằng **Gemini 2.5 Flash**.\n\n"
            "• **Cách chat:**\n"
            "  - Trò chuyện trực tiếp tại các kênh AI cấu hình sẵn.\n"
            "  - Tag tên bot `@Quán Trà <nội_dung>` ở bất kỳ kênh nào.\n"
            "  - Reply (trả lời) lại tin nhắn của bot."
        ),
        "summary": "Hỏi đáp với Gemini AI tại kênh cấu hình, tag bot hoặc reply bot.",
        "sections": [],
    },
    "eco": {
        "names": ["eco", "economy", "kinhte"],
        "icon": "🪙",
        "title": "Hệ Thống Kinh Tế (qtcoin)",
        "color": "gold",
        "sections": [
            (None, [
                cmd("bal", "bal [member]", "Xem số dư qtcoin của bạn hoặc người khác."),
                cmd("work", "work", "Làm việc kiếm qtcoin (hồi chiêu 30 giây)."),
                cmd("pay", "pay <member> <số_tiền>", "Chuyển qtcoin cho thành viên khác."),
                cmd("add", "add <member> <số_tiền>", "Cộng thêm qtcoin cho ai đó.", perm="Administrator"),
                cmd("remove", "remove <member> <số_tiền>", "Trừ bớt qtcoin của ai đó.", ["rem"], "Administrator"),
            ]),
            ("🎰 Cờ bạc (cược qtcoin, không phải tiền thật)", [
                cmd("cf", "cf <sap|ngua> <số_tiền>", "Cược Sấp/Ngửa, thắng x2.", ["coinflipbet"]),
                cmd("dendo", "dendo <do|den> <số_tiền>", "Cược Đỏ/Đen, thắng x2.", ["dd"]),
                cmd("taixiu", "taixiu <tai|xiu> <số_tiền>", "Cược Tài/Xỉu (3 xúc xắc), thắng x2. Ra Bão thì nhà cái luôn thắng.", ["tx"]),
            ]),
        ],
    },
    "mod": {
        "names": ["mod", "admin", "moderation", "quantri"],
        "icon": "🛡️",
        "title": "Lệnh Quản Trị & Cảnh Cáo",
        "color": "red",
        "sections": [
            (None, [
                cmd("warn", "warn <member> [lý_do]", "Cảnh cáo thành viên (tự kick nếu đạt giới hạn).", perm="Kick Members"),
                cmd("warn_setup", "warn_setup <số_lần>", "Cài số lần warn tối đa trước khi bị kick.", perm="Administrator"),
                cmd("kick", "kick <member> [lý_do]", "Kick thành viên ra khỏi server.", perm="Kick Members"),
                cmd("ban", "ban <member> [lý_do]", "Ban (cấm) thành viên.", perm="Ban Members"),
                cmd("softban", "softban <member> [ngày=1] [lý_do]", "Ban rồi unban ngay để xóa sạch tin nhắn gần đây.", perm="Ban Members"),
                cmd("honeypotsetup", "honeypotsetup", "Menu setup kênh bẫy Honeypot chống spam/tài khoản bị hack.", ["honeypot", "hpsetup"], perm="Administrator"),
                cmd("honeypot_wl", "honeypot_wl <add|remove|list> [@user|@role]", "Quản lý danh sách miễn trừ Honeypot.", ["hpwl"], perm="Administrator"),
                cmd("rolesetup", "rolesetup", "Menu setup bảng nút nhận Role tự động.", ["selfrole"], perm="Manage Roles"),
                cmd("role", "role <add|remove|info> ...", "Cấp, gỡ hoặc xem thông tin Role.", perm="Manage Roles"),
                cmd("roleaddall", "roleaddall <role> [all|humans]", "Cấp Role cho toàn bộ thành viên server.", perm="Manage Roles"),
                cmd("welcomesetup", "welcomesetup", "Menu setup Chào mừng, Tạm biệt và Welcome DM.", ["wsetup", "goodbyesetup"], perm="Administrator"),
                cmd("countsetup", "countsetup", "Menu setup 3 kênh đếm All Members, Members, Bots.", perm="Administrator"),
                cmd("arsetup", "arsetup", "Menu setup AutoResponder tự động trả lời từ khóa.", perm="Administrator"),
                cmd("stickysetup", "stickysetup", "Menu setup Sticky Message ghim cuối kênh.", ["sticky"], perm="Manage Messages"),
                cmd("partnersetup", "partnersetup", "Menu setup quản lý Server Partner (kênh, role, log, mẫu Ad).", ["psetup"], perm="Administrator"),
                cmd("partner", "partner [@đại_diện] <link/nội_dung>", "Đăng bài Partner & cấp role đối tác.", ["addpartner"]),
                cmd("partnerlist", "partnerlist", "Xem lịch sử đối tác Partner và BXH (`t!partnertop`, `t!partnerad`).", ["plist"]),
                cmd("clear", "clear <số_lượng>", "Xóa tin nhắn trong kênh (1-10000).", ["purge", "xoa"], "Manage Messages"),
                cmd("say", "say <nội_dung>", "Bot gửi lại nội dung bạn nhập và xóa tin nhắn gốc.", perm="Manage Messages"),
                cmd("dm", "dm <id_người_dùng> <nội_dung>", "Gửi tin nhắn riêng (DM) tới 1 người dùng bất kỳ bằng ID.", perm="Administrator"),
                cmd("backup", "backup", "Sao lưu dữ liệu warns/kinh tế/nhật ký (bot_data.json) thành file để tải về.", perm="Administrator"),
            ]),
        ],
    },
    "util": {
        "names": ["util", "utility", "tienich"],
        "icon": "⚙️",
        "title": "Lệnh Tiện Ích & Thông Tin",
        "color": "purple",
        "sections": [
            (None, [
                cmd("help", "help [danh_mục | lệnh]", "Mở bảng trợ giúp này."),
                cmd("ping", "ping", "Kiểm tra độ trễ (ping) của bot."),
                cmd("in4", "in4 [member]", "Xem thông tin chi tiết tài khoản Discord.", ["userinfo", "whois"]),
                cmd("avatar", "avatar [member]", "Xem và tải ảnh đại diện kích thước lớn.", ["av"]),
                cmd("serverinfo", "serverinfo", "Xem thông tin tổng quan về server hiện tại.", ["server", "svin4"]),
                cmd("membercount", "membercount", "Xem nhanh tổng thành viên (cả bot), người và bot.", ["mc"]),
                cmd("snipe", "snipe [stt]", "Xem chi tiết tin nhắn vừa bị xóa trong kênh."),
                cmd("steal", "steal <emoji|link>", "Cướp emoji từ server khác về server này.", ["stealemoji"], perm="Manage Emojis"),
                cmd("gayrate", "gayrate [@user]", "Đo chỉ số gayrate vui.", ["gay"]),
                cmd("poll", "poll <câu_hỏi>", "Tạo cuộc bình chọn với reaction 👍/👎."),
                cmd("texttoimage", "texttoimage <nội_dung>", "Biến đoạn chữ thành ảnh thẻ trích dẫn (tối đa 300 ký tự).", ["tti", "quote"]),
                cmd("afk", "afk [lý_do]", "Bật trạng thái AFK; bot sẽ báo thời gian AFK khi bạn nhắn lại hoặc bị tag.", ["setafk"]),
            ]),
        ],
    },
    "username": {
        "names": ["username", "name", "check"],
        "icon": "🔎",
        "title": "Kiểm Tra Username Discord",
        "color": "blurple",
        "sections": [
            (None, [
                cmd("checkusername", "checkusername <tên>", "Kiểm tra 1 username còn trống không (hồi chiêu 5 giây).", ["check4c", "checkname", "cu"]),
                cmd("checklist", "checklist <tên1> <tên2> ...", "Kiểm tra tối đa 15 username cùng lúc (hồi chiêu 30 giây)."),
            ]),
        ],
    },
    "music": {
        "names": ["music", "nhac", "nghenhac"],
        "icon": "🎶",
        "title": "Nghe Nhạc Trong Kênh Thoại",
        "color": "blurple",
        "sections": [
            (None, [
                cmd("play", "play <tên bài / link / playlist>", "Phát nhạc từ tên bài, link/playlist YouTube, SoundCloud, Spotify hoặc link file âm thanh.", ["p"]),
                cmd("join", "join", "Cho bot vào kênh thoại bạn đang ở.", ["j"]),
                cmd("skip", "skip", "Bỏ qua bài đang phát (cần vote nếu kênh đông người).", ["s", "next"]),
                cmd("pause", "pause", "Tạm dừng bài đang phát."),
                cmd("resume", "resume", "Tiếp tục phát.", ["unpause"]),
                cmd("queue", "queue", "Xem hàng chờ phát nhạc.", ["q"]),
                cmd("nowplaying", "nowplaying", "Xem bài đang phát.", ["np"]),
                cmd("volume", "volume [0-150]", "Xem hoặc chỉnh âm lượng.", ["vol"]),
                cmd("loop", "loop", "Bật/tắt lặp lại bài đang phát."),
                cmd("shuffle", "shuffle", "Xáo trộn thứ tự hàng chờ."),
                cmd("stop", "stop", "Dừng hẳn, xóa hàng chờ và rời kênh thoại."),
                cmd("leave", "leave", "Rời kênh thoại (giữ nguyên hàng chờ).", ["dc", "disconnect"]),
                cmd("lyric", "lyric [tên_bài]", "Tìm lời bài hát (bỏ trống để tìm bài đang phát).", ["lyrics", "loi"]),
                cmd("profile", "profile [@người]", "Xem thẻ ảnh thống kê nghe nhạc (Top Servers, Friends, Tracks).", ["pfcard", "musicprofile"]),
                cmd("playfolder", "playfolder <tên_folder>", "Phát toàn bộ file nhạc trong thư mục.", ["pf", "folder"]),
                cmd("folders", "folders", "Xem danh sách thư mục nhạc hiện có.", ["listfolders"]),
            ]),
        ],
    },
    "translate": {
        "names": ["translate", "dich", "dịch"],
        "icon": "🌐",
        "title": "Dịch Ngôn Ngữ",
        "color": "blurple",
        "text": (
            "Thả reaction 🌐 lên bất kỳ tin nhắn nào để bot tự dịch nhanh sang tiếng Việt.\n"
            "Ngôn ngữ có thể gõ bằng mã (`en`, `ja`, `ko`, `zh`...) hoặc tên tiếng Việt (`anh`, `nhật`, `hàn`, `trung`...)."
        ),
        "sections": [
            (None, [
                cmd("translate", "translate <ngôn_ngữ> <nội_dung>", "Dịch văn bản sang ngôn ngữ chỉ định (mặc định: Tiếng Việt). Trả lời 1 tin nhắn + gõ lệnh để dịch tin đó.", ["tr", "dich"]),
            ]),
        ],
    },
    "troll": {
        "names": ["troll", "quay", "fun"],
        "icon": "🤡",
        "title": "Quậy & Troll Bạn Bè",
        "color": "orange",
        "sections": [
            (None, [
                cmd("fakeban", "fakeban @user [lý_do]", "Giả vờ ban rồi lật kèo trêu bạn bè.", ["fban"]),
                cmd("hack", "hack [@user]", "Giả lập hack tài khoản vui."),
                cmd("sayas", "sayas @user <nội_dung>", "Nhắn tin giả danh tên & avatar người khác.", ["impersonate", "nhai"]),
                cmd("ghostping", "ghostping @user", "Tag trộm rồi xóa tin ngay lập tức.", ["gp"]),
                cmd("bomb", "bomb [@user]", "Đặt bom đếm ngược phát nổ.", ["bom"]),
                cmd("roast", "roast [@user]", "Cà khịa nhẹ một người bạn.", ["cakhia"]),
                cmd("iq", "iq [@user]", "Đo chỉ số IQ ngẫu nhiên."),
                cmd("clown", "clown [@user]", "Đo độ hề của bạn bè.", ["he"]),
            ]),
        ],
    },
    "game": {
        "names": ["game", "minigame", "minigames", "tro_choi"],
        "icon": "🎮",
        "title": "Minigame Giải Trí",
        "color": "green",
        "sections": [
            (None, [
                cmd("truthordare", "truthordare [that|thach] [@người]", "Chơi Thật hay Thách, có thể chỉ định người chơi.", ["tht", "thathaythach"]),
                cmd("rps", "rps <keo|bua|bao>", "Oẳn tù tì (Kéo Búa Bao) với bot.", ["kbb", "keobuabao"]),
                cmd("roll", "roll [NdM]", "Tung xúc xắc, VD `roll 2d6`.", ["xucxac", "dice"]),
                cmd("coinflip", "coinflip", "Tung đồng xu Ngửa/Sấp.", ["txu", "tungxu"]),
                cmd("guessnumber", "guessnumber [max]", "Đoán số bí mật từ 1 đến max (mặc định 100).", ["doanso"]),
            ]),
        ],
    },
    "settings": {
        "names": ["settings", "caidat", "config"],
        "icon": "⚙️",
        "title": "Cài Đặt Server",
        "color": "teal",
        "sections": [
            (None, [
                cmd("settings", "settings", "Xem prefix và ngôn ngữ mặc định hiện tại của server.", ["caidat"]),
                cmd("setprefix", "setprefix <prefix_mới>", "Đổi prefix riêng cho server này.", perm="Administrator"),
                cmd("setlanguage", "setlanguage <vi|en>", "Đổi ngôn ngữ mặc định cho AI/Translate.", ["setlang"], "Administrator"),
                cmd("resetsettings", "resetsettings", "Đưa prefix/ngôn ngữ về mặc định ban đầu.", perm="Administrator"),
            ]),
        ],
    },
    "ticket": {
        "names": ["ticket"],
        "icon": "🎫",
        "title": "Hệ Thống Ticket Hỗ Trợ",
        "color": "green",
        "sections": [
            (None, [
                cmd("ticket_setup", "ticket_setup", "Mở menu cài đặt toàn diện cho hệ thống Ticket (danh mục, role, log, câu chào).", ["ticketsetup", "tsetup"], perm="Administrator"),
                cmd("ticketpanel", "ticketpanel [#kênh]", "Gửi bảng nút mở Ticket vào kênh chỉ định.", ["tpanel"], perm="Administrator"),
                cmd("ticket", "ticket", "Tạo kênh riêng tư để trao đổi với Ban Quản Trị."),
                cmd("close_ticket", "close_ticket", "Đóng, xuất Transcript và xóa kênh ticket hiện tại.", ["closeticket"]),
            ]),
        ],
    },
    "voicemaster": {
        "names": ["voicemaster", "vm", "voice"],
        "icon": "🔊",
        "title": "Phòng Thoại Riêng (VoiceMaster)",
        "color": "blurple",
        "sections": [
            (None, [
                cmd("vmsetup", "vmsetup [#kênh_thoại]", "Đặt kênh thoại Tạo Phòng (Join-to-Create); tự lưu tên phòng cũ của từng người.", perm="Administrator"),
                cmd("vminterface", "vminterface", "Gửi bảng nút bấm điều khiển phòng thoại tạm (Đổi tên, Giới hạn, Khóa, Kick, Claim).", perm="Administrator"),
            ]),
        ],
    },
    "owner": {
        "names": ["owner"],
        "icon": "👑",
        "title": "Lệnh Quản Lý Dành Cho Owner",
        "color": "dark_gold",
        "owner_only": True,
        "sections": [
            ("📣 Đăng nội dung cố định (TOS/Nội quy/Bảng giá)", [
                cmd("setchannel", "setchannel <loại> <#kênh>", "Gán kênh cho 1 loại nội dung. Loại dựng sẵn: `tos`, `rules`, `pricing`, `privacy` (hoặc tự đặt tên).", ["setkenh"]),
                cmd("send", "send <loại>", "Bot hỏi nội dung rồi đăng vào kênh đã gán cho loại đó.", ["post", "gui"]),
                cmd("channels", "channels", "Xem danh sách loại đã gán kênh.", ["dskenh"]),
                cmd("removechannel", "removechannel <loại>", "Bỏ gán kênh của 1 loại.", ["xoakenh"]),
            ]),
            ("🔎 Quét username", [
                cmd("findusername", "findusername [3c|4c|5c|3l|4l|5l] [số_lượng] [delay]", "Quét ngẫu nhiên username (c=chữ+số, l=chỉ chữ). Gõ không kèm gì để hiện nút bấm chọn nhanh.", ["fu"]),
                cmd("findpattern", "findpattern <mẫu> [delay]", "Quét theo mẫu, `?` = 1 ký tự bất kỳ. VD: `a??b`.", ["fp"]),
                cmd("checkfile", "checkfile [delay]", "Đính kèm file `.txt` (mỗi dòng 1 tên) để check, tối đa 300 tên.", ["ckf"]),
            ]),
            ("🎛️ Điều khiển lượt quét", [
                cmd("statususername", "statususername", "Xem tiến độ, rate limit và thống kê."),
                cmd("pauseusername", "pauseusername", "Tạm dừng lượt quét."),
                cmd("resumeusername", "resumeusername", "Tiếp tục lượt quét đã tạm dừng."),
                cmd("stopusername", "stopusername", "Dừng hẳn lượt quét."),
            ]),
            ("📺 Ghi vào chủ đề kênh", [
                cmd("settopicchannel", "settopicchannel <preset> <id_kênh>", "Gán kênh để tự ghi username trống vào chủ đề (topic) kênh đó. VD: `settopicchannel 4s 123...`"),
                cmd("topicchannels", "topicchannels", "Xem danh sách kênh đang nhận cập nhật chủ đề theo từng preset."),
            ]),
            ("💾 Dữ liệu username", [
                cmd("foundusername", "foundusername", "Xem các username trống đã tìm được (được lưu lại)."),
                cmd("clearcacheusername", "clearcacheusername", "Xóa bộ nhớ đệm kết quả check."),
            ]),
            ("🧩 Quản lý Cog", [
                cmd("load", "load <tên_cog>", "Nạp một Cog mới."),
                cmd("unload", "unload <tên_cog>", "Gỡ một Cog đang chạy."),
                cmd("reload", "reload [tên_cog]", "Tải lại code của Cog (bỏ trống = tất cả)."),
                cmd("cogs", "cogs", "Xem danh sách Cog đang chạy và file trong thư mục cogs."),
            ]),
            ("💻 Code / BDFD / Chuyển tiếp / 24-7", [
                cmd("code", "code <code | dm user_id nội_dung>", "Chạy Python (hỗ trợ await), biểu thức, cú pháp BDFD ($...), hoặc gửi DM theo ID."),
                cmd("bdfd", "bdfd <script>", "Chạy trực tiếp cú pháp BDFD ($sum, $addBal, $if...).", ["bd"]),
                cmd("24/7", "24/7", "Bật/tắt chế độ giữ kênh thoại 24/7 (chống tự rời khi hết nhạc).", ["247", "stay"]),
                cmd("setforward", "setforward [kênh_nguồn] <kênh_đích>", "Chuyển tiếp tin nhắn qua Webhook sang kênh cố định (hỗ trợ xuyên server)."),
                cmd("removeforward", "removeforward [kênh_nguồn]", "Tắt chuyển tiếp tin nhắn ở kênh nguồn.", ["unforward"]),
                cmd("forwards", "forwards", "Xem danh sách các kênh đang chuyển tiếp."),
            ]),
            ("📜 Nhật ký", [
                cmd("history", "history", "Xem 10 nhật ký sử dụng lệnh gần nhất.", ["hist", "logs"]),
                cmd("clear_history", "clear_history", "Xóa toàn bộ nhật ký sử dụng lệnh."),
            ]),
        ],
    },
}

# thứ tự hiển thị ở menu chính (owner tách riêng)
MENU_ORDER = ["ai", "eco", "mod", "util", "username", "music", "voicemaster", "translate", "game", "troll", "settings", "ticket"]


def make_color(name: str) -> discord.Color:
    return getattr(discord.Color, name)()


def format_cmd(prefix: str, c: dict) -> str:
    line = f"`{prefix}{c['usage']}` — {c['desc']}"
    extra = []
    if c["aliases"]:
        extra.append("alias: " + ", ".join(f"`{a}`" for a in c["aliases"]))
    if c["perm"]:
        extra.append(f"quyền: {c['perm']}")
    if extra:
        line += " *(" + "; ".join(extra) + ")*"
    return line


def split_lines(lines: list[str], limit: int = 1000) -> list[str]:
    """Gộp các dòng thành các khối không vượt quá giới hạn ký tự của 1 field."""
    chunks, cur = [], ""
    for line in lines:
        if cur and len(cur) + len(line) + 1 > limit:
            chunks.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        chunks.append(cur)
    return chunks


def find_category(key: str):
    key = key.lower()
    for cat_id, cat in CATEGORIES.items():
        if key in cat["names"]:
            return cat_id, cat
    return None, None


def find_command(key: str):
    key = key.lower()
    for cat_id, cat in CATEGORIES.items():
        for _, cmds in cat["sections"]:
            for c in cmds:
                if key == c["name"] or key in c["aliases"]:
                    return cat_id, cat, c
    return None, None, None


class HelpCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def is_owner(self, ctx) -> bool:
        return ctx.author.id == OWNER_ID

    def footer(self, embed, ctx):
        embed.set_footer(text=f"Yêu cầu bởi {ctx.author.name}", icon_url=ctx.author.display_avatar.url)
        embed.timestamp = discord.utils.utcnow()
        if self.bot.user:
            embed.set_thumbnail(url=self.bot.user.display_avatar.url)
        return embed

    def build_menu(self, ctx) -> discord.Embed:
        prefix = ctx.prefix
        embed = discord.Embed(
            title="📚 Bảng Hướng Dẫn Sử Dụng - Quán Trà Bot",
            description=(
                f"Prefix của bot là `{prefix}`\n"
                f"• `{prefix}help <danh_mục>` xem chi tiết một nhóm. VD: `{prefix}help eco`\n"
                f"• `{prefix}help <lệnh>` xem cách dùng một lệnh. VD: `{prefix}help warn`\n"
                "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
                f"💬 **Support Server:** [Tham gia tại đây]({SUPPORT_URL})"
            ),
            color=discord.Color.teal(),
        )
        if self.bot.user:
            embed.set_author(name=f"{self.bot.user.name} • Trung tâm trợ giúp", icon_url=self.bot.user.display_avatar.url)
        for cat_id in MENU_ORDER:
            cat = CATEGORIES[cat_id]
            if cat_id == "ai":
                value = cat["summary"]
            else:
                names = [c["name"] for _, cmds in cat["sections"] for c in cmds]
                value = " ".join(f"`{prefix}{n}`" for n in names)
            alias = "/".join(cat["names"][:2])
            embed.add_field(name=f"{cat['icon']} {alias} — {cat['title']}", value=value, inline=False)

        if self.is_owner(ctx):
            embed.add_field(
                name="👑 owner — Dành cho Owner",
                value=f"Danh sách lệnh Owner được tách riêng: gõ `{prefix}help owner`",
                inline=False,
            )
        return self.footer(embed, ctx)

    def build_category(self, ctx, cat: dict) -> discord.Embed:
        prefix = ctx.prefix
        embed = discord.Embed(title=f"{cat['icon']} {cat['title']}", color=make_color(cat["color"]))
        if cat.get("text"):
            embed.description = cat["text"]
        for title, cmds in cat["sections"]:
            lines = [format_cmd(prefix, c) for c in cmds]
            for i, chunk in enumerate(split_lines(lines)):
                name = title or "Danh sách lệnh"
                if i:
                    name += " (tiếp)"
                embed.add_field(name=name, value=chunk, inline=False)
        return self.footer(embed, ctx)

    def build_command(self, ctx, cat: dict, c: dict) -> discord.Embed:
        prefix = ctx.prefix
        embed = discord.Embed(
            title=f"📖 Lệnh {prefix}{c['name']}",
            description=c["desc"],
            color=make_color(cat["color"]),
        )
        embed.add_field(name="Cách dùng", value=f"`{prefix}{c['usage']}`", inline=False)
        if c["aliases"]:
            embed.add_field(name="Tên gọi khác", value=", ".join(f"`{prefix}{a}`" for a in c["aliases"]), inline=False)
        if c["perm"]:
            embed.add_field(name="Quyền cần có", value=c["perm"], inline=False)
        embed.add_field(name="Nhóm", value=f"{cat['icon']} {cat['title']}", inline=False)
        embed.add_field(name="Ký hiệu", value="`<...>` bắt buộc • `[...]` tùy chọn", inline=False)
        return self.footer(embed, ctx)

    @commands.hybrid_command(name="help")
    async def help_command(self, ctx, *, query: str = None):
        """Hiển thị bảng trợ giúp hướng dẫn sử dụng bot"""
        prefix = ctx.prefix

        if not query:
            return await ctx.send(embed=self.build_menu(ctx))

        query = query.strip().lower().removeprefix(prefix.lower())

        # 1. Danh mục
        cat_id, cat = find_category(query)
        if cat:
            if cat.get("owner_only") and not self.is_owner(ctx):
                return await ctx.send("❌ Bạn không có quyền xem danh mục Owner!")
            return await ctx.send(embed=self.build_category(ctx, cat))

        # 2. Từng lệnh
        cat_id, cat, c = find_command(query)
        if c and not (cat.get("owner_only") and not self.is_owner(ctx)):
            return await ctx.send(embed=self.build_command(ctx, cat, c))

        await ctx.send(f"❌ Không tìm thấy danh mục hoặc lệnh `{query}`. Gõ `{prefix}help` để xem danh sách!")


async def setup(bot):
    await bot.add_cog(HelpCog(bot))
