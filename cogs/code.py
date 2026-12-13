import ast
import asyncio
import contextlib
import io
import os
import re
import sys
import textwrap
import traceback
import zipfile

import discord
from discord.ext import commands


class CodeCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _is_owner(self, ctx) -> bool:
        if self.bot.owner_id is not None and ctx.author.id == self.bot.owner_id:
            return True
        if self.bot.owner_ids is not None and ctx.author.id in self.bot.owner_ids:
            return True
        return False

    @staticmethod
    def _strip_code_block(text: str) -> str:
        stripped = text.strip()
        if stripped.startswith("```") and stripped.endswith("```") and len(stripped) >= 6:
            lines = stripped.splitlines()
            if len(lines) >= 2 and lines[-1].strip() == "```":
                return "\n".join(lines[1:-1]).strip("\n")
        return text

    @staticmethod
    async def _send_output(ctx, content: str, *, code_lang: str = None):
        if code_lang is not None:
            formatted = f"```{code_lang}\n{content}\n```"
        else:
            formatted = content

        if len(formatted) <= 2000:
            await ctx.send(formatted)
        else:
            buf = io.BytesIO(content.encode("utf-8"))
            await ctx.send(file=discord.File(buf, filename="output.txt"))

    async def _handle_dm(self, ctx, raw_input: str):
        parts = raw_input.lstrip().split(None, 2)
        if len(parts) < 3:
            return await ctx.send("❌ Thiếu tham số. Cú pháp: `t!code dm <user_id> <message>`")

        user_id_str, dm_message = parts[1], parts[2]
        cleaned_id = user_id_str.strip("<@!>")
        try:
            user_id = int(cleaned_id)
        except ValueError:
            return await ctx.send(f"❌ `user_id` không hợp lệ: `{user_id_str}`")

        try:
            user = await self.bot.fetch_user(user_id)
            await user.send(dm_message)
            await ctx.send(f"✅ Đã gửi DM tới `{user}` (`{user.id}`).")
        except discord.NotFound:
            await ctx.send(f"❌ Không tìm thấy user với ID `{user_id}`.")
        except discord.Forbidden:
            await ctx.send(f"❌ Không thể gửi DM tới `{user_id}` (user chặn DM hoặc không chung server).")
        except Exception as e:
            await ctx.send(f"❌ Lỗi khi gửi DM tới `{user_id}`: `{e}`")

    @commands.command(name="code")
    async def code(self, ctx, *, raw_input: str = None):
        """Thực thi code Python / gửi DM (chỉ Owner)"""
        if not self._is_owner(ctx):
            return

        if not raw_input or not raw_input.strip():
            return await ctx.send("❌ Thiếu đầu vào. Ví dụ: `t!code 1+1` hoặc `t!code dm <user_id> <message>`.")

        # Case 1: t!code dm <user_id> <message>
        first_token = raw_input.lstrip().split(None, 1)[0].lower()
        if first_token == "dm":
            return await self._handle_dm(ctx, raw_input)

        code_text = textwrap.dedent(self._strip_code_block(raw_input)).strip()
        if not code_text:
            return await self._send_output(ctx, raw_input, code_lang="")

        # Parse AST để kiểm tra cú pháp hợp lệ
        try:
            tree = ast.parse(code_text, mode="exec")
        except SyntaxError:
            # Tự động nhận diện BDFD nếu có tag $... và BDFDCog đang chạy
            if re.search(r"\$[A-Za-z_][A-Za-z0-9_]*", code_text):
                bdfd_cog = self.bot.get_cog("BDFDCog")
                if bdfd_cog is not None:
                    try:
                        bdfd_out = await bdfd_cog._run_bdfd(code_text, ctx)
                    except Exception as e:
                        return await ctx.send(f"❌ BDFD Error: `{e}`")
                    if bdfd_out != code_text or "$" not in bdfd_out:
                        if bdfd_out.strip():
                            return await self._send_output(ctx, bdfd_out)
                        return
            # Case 5: Đầu vào không phải code/biểu thức hợp lệ -> trả về trong block ```
            return await self._send_output(ctx, code_text, code_lang="")

        if not tree.body:
            return await self._send_output(ctx, code_text, code_lang="")

        # Kiểm tra nếu chỉ là 1 định danh đơn lẻ (vd: "Hello") không tồn tại trong scope
        is_single_bare_name = (
            len(tree.body) == 1
            and isinstance(tree.body[0], ast.Expr)
            and isinstance(tree.body[0].value, ast.Name)
        )

        # Nếu câu lệnh cuối là biểu thức (Expr), chuyển thành Return để lấy giá trị trả về
        if isinstance(tree.body[-1], ast.Expr):
            tree.body[-1] = ast.Return(value=tree.body[-1].value)

        # Bọc toàn bộ vào async def __ex():
        func_def = ast.AsyncFunctionDef(
            name="__ex",
            args=ast.arguments(
                posonlyargs=[],
                args=[],
                vararg=None,
                kwonlyargs=[],
                kw_defaults=[],
                kwarg=None,
                defaults=[],
            ),
            body=tree.body,
            decorator_list=[],
            returns=None,
        )
        wrapper_module = ast.Module(body=[func_def], type_ignores=[])
        ast.fix_missing_locations(wrapper_module)

        compiled = compile(wrapper_module, filename="<t!code>", mode="exec")

        called_ctx_send = False
        orig_send = ctx.send
        send_patched = False

        async def tracked_send(*args, **kwargs):
            nonlocal called_ctx_send
            called_ctx_send = True
            return await orig_send(*args, **kwargs)

        try:
            ctx.send = tracked_send
            send_patched = True
        except AttributeError:
            send_patched = False

        env = {
            "bot": self.bot,
            "ctx": ctx,
            "discord": discord,
            "commands": commands,
            "channel": ctx.channel,
            "author": ctx.author,
            "guild": ctx.guild,
            "message": ctx.message,
            "asyncio": asyncio,
            "os": os,
            "sys": sys,
            "__builtins__": __builtins__,
        }

        if is_single_bare_name:
            name_id = tree.body[0].value.id
            builtin_dict = __builtins__ if isinstance(__builtins__, dict) else vars(__builtins__)
            if name_id not in env and name_id not in builtin_dict:
                if send_patched and "send" in getattr(ctx, "__dict__", {}):
                    del ctx.send
                return await self._send_output(ctx, code_text, code_lang="")

        stdout_buf = io.StringIO()
        try:
            exec(compiled, env)
            with contextlib.redirect_stdout(stdout_buf):
                result = await env["__ex"]()
        except Exception:
            tb = traceback.format_exc()
            return await self._send_output(ctx, tb, code_lang="py")
        finally:
            if send_patched and "send" in getattr(ctx, "__dict__", {}):
                del ctx.send

        stdout_val = stdout_buf.getvalue()

        # Nếu có stdout thì gửi stdout
        if stdout_val:
            await self._send_output(ctx, stdout_val.rstrip("\n"))

        # Case 4: Nếu code có gọi ctx.send(...) (hoặc trả về discord.Message), gửi thêm block ```py ... ```
        if called_ctx_send or isinstance(result, discord.Message):
            return await self._send_output(ctx, code_text, code_lang="py")

        # Case 2: Biểu thức trả về giá trị (khác None)
        if result is not None:
            result_str = str(result)
            if result_str == "":
                result_str = repr(result)
            return await self._send_output(ctx, result_str)

        # Edge case: Lệnh chạy thành công nhưng không có stdout và không có trị trả về
        if not stdout_val:
            await ctx.send("✅ Đã thực thi (không có output).")


    @commands.command(name="apply", aliases=["updatezip"])
    async def apply_update(self, ctx):
        """(Owner) Đính kèm file .zip hoặc .py để cập nhật & reload cog trực tiếp trên Discord."""
        if not self._is_owner(ctx):
            return
        if not ctx.message.attachments:
            return await ctx.send("❌ Hãy đính kèm file `.zip` hoặc `.py` cùng với lệnh `t!apply`.")

        att = ctx.message.attachments[0]
        raw = await att.read()
        reloaded, saved, skipped = [], [], []

        if att.filename.lower().endswith(".zip"):
            try:
                zf = zipfile.ZipFile(io.BytesIO(raw))
            except Exception as e:
                return await ctx.send(f"❌ File zip không hợp lệ: `{e}`")
            with zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    rel = os.path.normpath(info.filename).lstrip("/\\")
                    if rel.startswith("..") or os.path.isabs(rel):
                        continue
                    if rel.lower().endswith(".json"):
                        skipped.append(rel)
                        continue
                    os.makedirs(os.path.dirname(rel) or ".", exist_ok=True)
                    with open(rel, "wb") as f:
                        f.write(zf.read(info.filename))
                    saved.append(rel)
                    if rel.startswith("cogs" + os.sep) and rel.endswith(".py"):
                        ext = "cogs." + os.path.splitext(os.path.basename(rel))[0]
                        if ext in self.bot.extensions:
                            await self.bot.reload_extension(ext)
                        else:
                            await self.bot.load_extension(ext)
                        reloaded.append(ext)
        elif att.filename.lower().endswith(".py"):
            rel = os.path.join("cogs", att.filename)
            os.makedirs("cogs", exist_ok=True)
            with open(rel, "wb") as f:
                f.write(raw)
            saved.append(rel)
            ext = "cogs." + os.path.splitext(att.filename)[0]
            if ext in self.bot.extensions:
                await self.bot.reload_extension(ext)
            else:
                await self.bot.load_extension(ext)
            reloaded.append(ext)
        else:
            return await ctx.send("❌ Chỉ hỗ trợ file `.zip` hoặc `.py`.")

        msg = f"✅ Đã cập nhật **{len(saved)}** file: `{'`, `'.join(saved) if saved else 'Không có'}`"
        if reloaded:
            msg += f"\n🔄 Đã reload: `{'`, `'.join(reloaded)}`"
        if skipped:
            msg += f"\n⏭️ Bỏ qua file dữ liệu: `{'`, `'.join(skipped)}`"
        await ctx.send(msg)

async def setup(bot):
    await bot.add_cog(CodeCog(bot))
