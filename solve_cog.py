import sympy as sp
import discord
from discord.ext import commands

class MathCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # --- Backend Helper Methods for AI Tool Invocation ---

    def solve_expression(self, expression: str, **kwargs) -> str:
        try:
            if '=' in expression:
                lhs, rhs = expression.split('=')
                lhs_sym = sp.sympify(lhs)
                rhs_sym = sp.sympify(rhs)
                equation = sp.Eq(lhs_sym, rhs_sym)
                solutions = sp.solve(equation)
                print(f"Solving equation: {equation}, Solutions: {solutions}")
                return f"**Solution:** `{solutions}`"
            else:
                parsed_expression = sp.sympify(expression)
                simplified_expression = sp.simplify(parsed_expression)
                print(f"Simplified expression: {parsed_expression} -> {simplified_expression}")
                return f"**Simplified:** `{simplified_expression}`"
        except (sp.SympifyError, TypeError, Exception):
            return "❌ Invalid mathematical expression."

    # --- Commands ---

    @commands.command(name="solve", help="Solves or simplifies a math expression (e.g. !solve 2*x+5=15)")
    async def solve(self, ctx: commands.Context, *, user_expression: str):
        result = self.solve_expression(user_expression)
        await ctx.send(result)

async def setup(bot: commands.Bot):
    await bot.add_cog(MathCog(bot))