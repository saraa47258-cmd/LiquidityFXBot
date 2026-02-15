"""
Gold Market Chart Generator - Creates professional technical analysis charts
"""
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for Docker
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.patches as mpatches
from mpl_finance import candlestick_ohlc  # type: ignore
import numpy as np
import pandas as pd
import io
import logging
import config

logger = logging.getLogger(__name__)

# Use mplfinance if available, fallback to manual
try:
    import mplfinance as mpf
    HAS_MPLFINANCE = True
except ImportError:
    HAS_MPLFINANCE = False


class ChartGenerator:
    """Professional chart generator for gold analysis"""

    def __init__(self):
        plt.style.use(config.CHART_STYLE)

    def generate_full_chart(self, df, analysis_result, timeframe="1h"):
        """Generate comprehensive analysis chart"""
        try:
            fig, axes = plt.subplots(4, 1, figsize=config.CHART_FIGSIZE,
                                      gridspec_kw={"height_ratios": [3, 1, 1, 1]})
            fig.suptitle(f"🏆 Gold (XAU/USD) Analysis - {timeframe.upper()}",
                        fontsize=16, fontweight="bold", color="gold", y=0.98)

            df_plot = df.tail(100).copy()
            dates = df_plot.index

            # ── Panel 1: Price + MAs + Bollinger Bands ──
            ax1 = axes[0]
            ax1.plot(dates, df_plot["Close"], color="#FFD700", linewidth=1.5, label="Price")

            # Moving Averages
            sma20 = df_plot["Close"].rolling(20).mean()
            sma50 = df_plot["Close"].rolling(50).mean()
            ema9 = df_plot["Close"].ewm(span=9, adjust=False).mean()
            ema21 = df_plot["Close"].ewm(span=21, adjust=False).mean()

            ax1.plot(dates, sma20, color="#00BFFF", linewidth=0.8, alpha=0.7, label="SMA 20")
            ax1.plot(dates, sma50, color="#FF6347", linewidth=0.8, alpha=0.7, label="SMA 50")
            ax1.plot(dates, ema9, color="#7CFC00", linewidth=0.6, alpha=0.5, label="EMA 9")
            ax1.plot(dates, ema21, color="#FF69B4", linewidth=0.6, alpha=0.5, label="EMA 21")

            # Bollinger Bands
            bb_middle = df_plot["Close"].rolling(20).mean()
            bb_std = df_plot["Close"].rolling(20).std()
            bb_upper = bb_middle + (bb_std * 2)
            bb_lower = bb_middle - (bb_std * 2)
            ax1.fill_between(dates, bb_upper, bb_lower, alpha=0.1, color="cyan")
            ax1.plot(dates, bb_upper, color="cyan", linewidth=0.5, alpha=0.5)
            ax1.plot(dates, bb_lower, color="cyan", linewidth=0.5, alpha=0.5)

            # Support/Resistance lines
            if analysis_result:
                sr = analysis_result.get("support_resistance", {})
                if "R1" in sr:
                    ax1.axhline(y=sr["R1"], color="red", linestyle="--", alpha=0.5, linewidth=0.7)
                    ax1.text(dates[-1], sr["R1"], f"R1: ${sr['R1']}", color="red", fontsize=7)
                if "S1" in sr:
                    ax1.axhline(y=sr["S1"], color="green", linestyle="--", alpha=0.5, linewidth=0.7)
                    ax1.text(dates[-1], sr["S1"], f"S1: ${sr['S1']}", color="green", fontsize=7)
                if "pivot" in sr:
                    ax1.axhline(y=sr["pivot"], color="yellow", linestyle="-.", alpha=0.4, linewidth=0.6)

            ax1.set_ylabel("Price ($)", color="white")
            ax1.legend(loc="upper left", fontsize=7, framealpha=0.3)
            ax1.set_title("Price Action + Moving Averages + Bollinger Bands", fontsize=10, color="white")
            ax1.grid(True, alpha=0.2)

            # ── Panel 2: RSI + Stochastic ──
            ax2 = axes[1]
            rsi = self._calc_rsi(df_plot)
            ax2.plot(dates, rsi, color="#FFD700", linewidth=1, label="RSI")
            ax2.axhline(y=70, color="red", linestyle="--", linewidth=0.7, alpha=0.7)
            ax2.axhline(y=30, color="green", linestyle="--", linewidth=0.7, alpha=0.7)
            ax2.axhline(y=50, color="gray", linestyle="-.", linewidth=0.5, alpha=0.5)
            ax2.fill_between(dates, rsi, 70, where=(rsi >= 70), alpha=0.3, color="red")
            ax2.fill_between(dates, rsi, 30, where=(rsi <= 30), alpha=0.3, color="green")
            ax2.set_ylabel("RSI", color="white")
            ax2.set_ylim(0, 100)
            ax2.legend(loc="upper left", fontsize=7, framealpha=0.3)
            ax2.set_title("RSI (Relative Strength Index)", fontsize=10, color="white")
            ax2.grid(True, alpha=0.2)

            # ── Panel 3: MACD ──
            ax3 = axes[2]
            ema12 = df_plot["Close"].ewm(span=12, adjust=False).mean()
            ema26 = df_plot["Close"].ewm(span=26, adjust=False).mean()
            macd = ema12 - ema26
            signal = macd.ewm(span=9, adjust=False).mean()
            histogram = macd - signal

            ax3.plot(dates, macd, color="#00BFFF", linewidth=1, label="MACD")
            ax3.plot(dates, signal, color="#FF6347", linewidth=1, label="Signal")
            colors = ["green" if v >= 0 else "red" for v in histogram]
            ax3.bar(dates, histogram, color=colors, alpha=0.6, width=0.02)
            ax3.axhline(y=0, color="gray", linewidth=0.5)
            ax3.set_ylabel("MACD", color="white")
            ax3.legend(loc="upper left", fontsize=7, framealpha=0.3)
            ax3.set_title("MACD (Moving Average Convergence Divergence)", fontsize=10, color="white")
            ax3.grid(True, alpha=0.2)

            # ── Panel 4: Volume ──
            ax4 = axes[3]
            vol_colors = ["green" if df_plot["Close"].iloc[i] >= df_plot["Open"].iloc[i] else "red"
                         for i in range(len(df_plot))]
            ax4.bar(dates, df_plot["Volume"], color=vol_colors, alpha=0.6)
            vol_ma = df_plot["Volume"].rolling(20).mean()
            ax4.plot(dates, vol_ma, color="yellow", linewidth=1, label="Vol MA(20)")
            ax4.set_ylabel("Volume", color="white")
            ax4.legend(loc="upper left", fontsize=7, framealpha=0.3)
            ax4.set_title("Volume Analysis", fontsize=10, color="white")
            ax4.grid(True, alpha=0.2)

            for ax in axes:
                ax.tick_params(colors="white", labelsize=7)
                ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d %H:%M"))
                ax.xaxis.set_major_locator(mdates.AutoDateLocator())

            plt.tight_layout()
            plt.subplots_adjust(top=0.94)

            # Save to buffer
            buf = io.BytesIO()
            plt.savefig(buf, format="png", dpi=config.CHART_DPI, bbox_inches="tight",
                       facecolor="#1a1a2e", edgecolor="none")
            buf.seek(0)
            plt.close(fig)

            logger.info(f"✅ Chart generated for {timeframe}")
            return buf
        except Exception as e:
            logger.error(f"❌ Error generating chart: {e}")
            plt.close("all")
            return None

    def generate_momentum_chart(self, df, timeframe="1h"):
        """Generate momentum-focused chart"""
        try:
            fig, axes = plt.subplots(3, 1, figsize=(14, 10),
                                      gridspec_kw={"height_ratios": [2, 1, 1]})
            fig.suptitle(f"📈 Gold Momentum Analysis - {timeframe.upper()}",
                        fontsize=14, fontweight="bold", color="gold")

            df_plot = df.tail(80).copy()
            dates = df_plot.index

            # Price
            ax1 = axes[0]
            ax1.plot(dates, df_plot["Close"], color="#FFD700", linewidth=1.5)
            ax1.set_title("Price", fontsize=10, color="white")
            ax1.grid(True, alpha=0.2)

            # Stochastic
            ax2 = axes[1]
            k_period = 14
            low_min = df_plot["Low"].rolling(window=k_period).min()
            high_max = df_plot["High"].rolling(window=k_period).max()
            stoch_k = 100 * ((df_plot["Close"] - low_min) / (high_max - low_min))
            stoch_d = stoch_k.rolling(window=3).mean()

            ax2.plot(dates, stoch_k, color="#00BFFF", linewidth=1, label="%K")
            ax2.plot(dates, stoch_d, color="#FF6347", linewidth=1, label="%D")
            ax2.axhline(y=80, color="red", linestyle="--", linewidth=0.7, alpha=0.7)
            ax2.axhline(y=20, color="green", linestyle="--", linewidth=0.7, alpha=0.7)
            ax2.fill_between(dates, stoch_k, 80, where=(stoch_k >= 80), alpha=0.3, color="red")
            ax2.fill_between(dates, stoch_k, 20, where=(stoch_k <= 20), alpha=0.3, color="green")
            ax2.set_title("Stochastic Oscillator", fontsize=10, color="white")
            ax2.set_ylim(0, 100)
            ax2.legend(fontsize=7, framealpha=0.3)
            ax2.grid(True, alpha=0.2)

            # ADX
            ax3 = axes[2]
            adx_data = self._calc_adx(df_plot)
            if adx_data is not None:
                ax3.plot(dates, adx_data["adx"], color="#FFD700", linewidth=1, label="ADX")
                ax3.plot(dates, adx_data["di_plus"], color="green", linewidth=0.8, label="+DI")
                ax3.plot(dates, adx_data["di_minus"], color="red", linewidth=0.8, label="-DI")
                ax3.axhline(y=25, color="gray", linestyle="--", linewidth=0.7, alpha=0.5)
                ax3.set_title("ADX (Trend Strength)", fontsize=10, color="white")
                ax3.legend(fontsize=7, framealpha=0.3)
            ax3.grid(True, alpha=0.2)

            for ax in axes:
                ax.tick_params(colors="white", labelsize=7)
                ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d %H:%M"))

            plt.tight_layout()

            buf = io.BytesIO()
            plt.savefig(buf, format="png", dpi=config.CHART_DPI, bbox_inches="tight",
                       facecolor="#1a1a2e", edgecolor="none")
            buf.seek(0)
            plt.close(fig)
            return buf
        except Exception as e:
            logger.error(f"❌ Error generating momentum chart: {e}")
            plt.close("all")
            return None

    def _calc_rsi(self, df, period=14):
        """Calculate RSI for charting"""
        delta = df["Close"].diff()
        gain = delta.where(delta > 0, 0)
        loss = -delta.where(delta < 0, 0)
        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    def _calc_adx(self, df, period=14):
        """Calculate ADX for charting"""
        try:
            high = df["High"]
            low = df["Low"]
            plus_dm = high.diff()
            minus_dm = -low.diff()
            plus_dm[plus_dm < 0] = 0
            minus_dm[minus_dm < 0] = 0

            tr1 = high - low
            tr2 = abs(high - df["Close"].shift(1))
            tr3 = abs(low - df["Close"].shift(1))
            tr = pd.DataFrame({"tr1": tr1, "tr2": tr2, "tr3": tr3}).max(axis=1)
            atr = tr.rolling(window=period).mean()

            plus_di = 100 * (plus_dm.rolling(window=period).mean() / atr)
            minus_di = 100 * (minus_dm.rolling(window=period).mean() / atr)
            dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
            adx = dx.rolling(window=period).mean()

            return {"adx": adx, "di_plus": plus_di, "di_minus": minus_di}
        except:
            return None
