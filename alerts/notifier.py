"""
Notification System - Send alerts via various channels
"""
import asyncio
import logging
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class Notifier:
    """Handle notifications across multiple channels"""
    
    def __init__(
        self,
        telegram_token: str = "",
        telegram_chat_id: str = "",
        discord_webhook: str = ""
    ):
        self.telegram_token = telegram_token
        self.telegram_chat_id = telegram_chat_id
        self.discord_webhook = discord_webhook
        self._http_session = None
    
    async def _get_session(self):
        """Get or create aiohttp session"""
        if self._http_session is None:
            try:
                import aiohttp
                self._http_session = aiohttp.ClientSession()
            except ImportError:
                logger.warning("aiohttp not installed, notifications disabled")
                return None
        return self._http_session
    
    async def close(self):
        """Close HTTP session"""
        if self._http_session:
            await self._http_session.close()
            self._http_session = None
    
    async def send(self, message: str, level: str = "info") -> bool:
        """Send notification to all configured channels"""
        success = True
        
        # Add timestamp and emoji based on level
        level_emoji = {
            'info': 'ℹ️',
            'warning': '⚠️',
            'error': '❌',
            'success': '✅'
        }
        emoji = level_emoji.get(level, 'ℹ️')
        timestamp = datetime.utcnow().strftime('%H:%M:%S UTC')
        formatted_msg = f"{emoji} [{timestamp}] {message}"
        
        # Send to Telegram
        if self.telegram_token and self.telegram_chat_id:
            if not await self._send_telegram(formatted_msg):
                success = False
        
        # Send to Discord
        if self.discord_webhook:
            if not await self._send_discord(formatted_msg, level):
                success = False
        
        # Always log
        log_level = getattr(logging, level.upper(), logging.INFO)
        logger.log(log_level, message)
        
        return success
    
    async def _send_telegram(self, message: str) -> bool:
        """Send message via Telegram bot"""
        session = await self._get_session()
        if not session:
            return False
        
        try:
            url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
            payload = {
                'chat_id': self.telegram_chat_id,
                'text': message,
                'parse_mode': 'HTML'
            }
            
            async with session.post(url, json=payload) as resp:
                if resp.status != 200:
                    logger.error(f"Telegram notification failed: {await resp.text()}")
                    return False
                return True
                
        except Exception as e:
            logger.error(f"Telegram notification error: {e}")
            return False
    
    async def _send_discord(self, message: str, level: str = "info") -> bool:
        """Send message via Discord webhook"""
        session = await self._get_session()
        if not session:
            return False
        
        try:
            # Discord color codes
            colors = {
                'info': 3447003,     # Blue
                'warning': 16776960, # Yellow
                'error': 15158332,   # Red
                'success': 3066993   # Green
            }
            
            payload = {
                'embeds': [{
                    'description': message,
                    'color': colors.get(level, 3447003),
                    'timestamp': datetime.utcnow().isoformat()
                }]
            }
            
            async with session.post(self.discord_webhook, json=payload) as resp:
                if resp.status not in [200, 204]:
                    logger.error(f"Discord notification failed: {await resp.text()}")
                    return False
                return True
                
        except Exception as e:
            logger.error(f"Discord notification error: {e}")
            return False
    
    async def send_trade_alert(
        self,
        symbol: str,
        side: str,
        quantity: float,
        price: float,
        strategy: str,
        pnl: Optional[float] = None
    ) -> bool:
        """Send formatted trade alert"""
        emoji = "🟢 BUY" if side.lower() == 'buy' else "🔴 SELL"
        
        message = f"""
<b>{emoji}: {symbol}</b>
Quantity: {quantity:.4f}
Price: ${price:,.2f}
Strategy: {strategy}
"""
        if pnl is not None:
            pnl_emoji = "📈" if pnl >= 0 else "📉"
            message += f"P&L: {pnl_emoji} ${pnl:,.2f}"
        
        return await self.send(message, "info")
    
    async def send_daily_summary(
        self,
        portfolio_value: float,
        daily_pnl: float,
        trade_count: int,
        winning_trades: int
    ) -> bool:
        """Send daily performance summary"""
        pnl_emoji = "📈" if daily_pnl >= 0 else "📉"
        win_rate = (winning_trades / trade_count * 100) if trade_count > 0 else 0
        
        message = f"""
<b>📊 Daily Summary</b>

Portfolio Value: ${portfolio_value:,.2f}
Daily P&L: {pnl_emoji} ${daily_pnl:,.2f}
Trades: {trade_count}
Win Rate: {win_rate:.1f}%
"""
        return await self.send(message, "info")
