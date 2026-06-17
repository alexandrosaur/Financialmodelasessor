import axios from 'axios';

const API_BASE_URL = 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export interface StockDataPoint {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface StockResponse {
  symbol: string;
  data: StockDataPoint[];
}

export const getStockData = async (symbol: string, period: string = '1y'): Promise<StockResponse> => {
  try {
    // Ensure symbol is a string
    const cleanSymbol = String(symbol).trim().toUpperCase();
    console.log(`📡 Fetching ${cleanSymbol} with period ${period}`);
    
    const response = await api.get<StockResponse>(`/api/stock/${cleanSymbol}?period=${period}`);
    console.log('📥 API Response:', response.data);
    return response.data;
  } catch (error) {
    console.error('❌ Error fetching stock data:', error);
    throw error;
  }
};

export const searchStock = async (query: string) => {
  try {
    const cleanQuery = String(query).trim().toUpperCase();
    const response = await api.get(`/api/search?q=${encodeURIComponent(cleanQuery)}`);
    return response.data;
  } catch (error) {
    console.error('Search error:', error);
    throw error;
  }
};

export const getStockInfo = async (symbol: string) => {
  try {
    const response = await api.get(`/api/stock/${symbol}/info`);
    return response.data;
  } catch (error) {
    console.error('Error fetching stock info:', error);
    throw error;
  }
};

export const getSearchHistory = async (limit: number = 10) => {
  try {
    const response = await api.get(`/api/search/history?limit=${limit}`);
    return response.data;
  } catch (error) {
    console.error('Error fetching search history:', error);
    throw error;
  }
};