import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from . import models

class StockService:
    @staticmethod
    def fetch_stock_data(symbol: str, period: str = "1mo"):
        """Fetch stock data from Yahoo Finance"""
        try:
            stock = yf.Ticker(symbol)
            hist = stock.history(period=period)
            
            if hist.empty:
                return None
            
            hist.reset_index(inplace=True)
            data = hist.to_dict('records')
            
            for record in data:
                if 'Date' in record:
                    record['date'] = record['Date'].isoformat()
                    del record['Date']
            
            return data
        except Exception as e:
            print(f"Error fetching stock data: {e}")
            return None

    @staticmethod
    def get_stock_info(symbol: str):
        """Get stock information"""
        try:
            stock = yf.Ticker(symbol)
            info = stock.info
            return info
        except Exception as e:
            print(f"Error fetching stock info: {e}")
            return None

    @staticmethod
    def save_search(db: Session, symbol: str):
        """Save search to history"""
        try:
            search = models.SearchHistory(symbol=symbol.upper())
            db.add(search)
            db.commit()
            print(f"✅ Saved search for {symbol}")
        except Exception as e:
            print(f"⚠️ Error saving search: {e}")
            db.rollback()

    @staticmethod
    def get_search_history(db: Session, limit: int = 10):
        """Get search history"""
        try:
            return db.query(models.SearchHistory).order_by(
                models.SearchHistory.search_date.desc()
            ).limit(limit).all()
        except Exception as e:
            print(f"Error getting search history: {e}")
            return []