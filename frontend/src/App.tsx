import React, { useState } from 'react';
import SearchBar from './components/SearchBar';
import DatePicker from './components/DatePicker';
import PriceChart from './components/PriceChart';
import { getStockData } from './services/api';

interface StockDataPoint {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

const App: React.FC = () => {
  const [symbol, setSymbol] = useState<string>('AAPL');
  const [data, setData] = useState<StockDataPoint[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string>('');
  const [startDate, setStartDate] = useState<string>('2010-01-01');
  const [endDate, setEndDate] = useState<string>('2020-12-31');

  const handleSearch = async (searchSymbol: string) => {
    if (!searchSymbol || typeof searchSymbol !== 'string') {
      setError('Please enter a valid stock symbol');
      return;
    }

    const cleanSymbol = searchSymbol.trim().toUpperCase();
    if (!cleanSymbol) {
      setError('Please enter a stock symbol');
      return;
    }

    setLoading(true);
    setError('');
    setSymbol(cleanSymbol);

    try {
      console.log(`🔍 Fetching data for ${cleanSymbol}...`);
      const response = await getStockData(cleanSymbol, '1y');
      console.log('📊 Response:', response);
      
      if (response && response.data && response.data.length > 0) {
        console.log(`✅ Received ${response.data.length} data points`);
        setData(response.data);
      } else {
        setError('No data found for this symbol');
        setData([]);
      }
    } catch (err) {
      console.error('❌ Search error:', err);
      setError('Error fetching stock data. Please try again.');
      setData([]);
    } finally {
      setLoading(false);
    }
  };

  const handleUpdateChart = () => {
    if (symbol) {
      handleSearch(symbol);
    }
  };

  return (
    <div style={styles.container}>
      <h1 style={styles.title}>📈 Financial Dashboard</h1>
      
      <SearchBar onSearch={handleSearch} loading={loading} />
      
      {error && <div style={styles.error}>{error}</div>}
      
      <div style={styles.dateContainer}>
        <DatePicker
          label="From"
          value={startDate}
          onChange={setStartDate}
        />
        <DatePicker
          label="To"
          value={endDate}
          onChange={setEndDate}
        />
        <button 
          onClick={handleUpdateChart} 
          style={styles.updateButton}
          disabled={loading}
        >
          Update Chart
        </button>
      </div>

      {loading && <div style={styles.loading}>Loading data...</div>}
      
      {!loading && data.length > 0 && (
        <div>
          <div style={styles.stats}>
            <p>📊 Showing {data.length} data points for <strong>{symbol}</strong></p>
          </div>
          {/* FIXED: Changed chartData to data */}
          <PriceChart data={data} symbol={symbol} loading={loading} />
        </div>
      )}
      
      {!loading && data.length === 0 && !error && (
        <div style={styles.emptyState}>
          <p>🔍 Enter a stock symbol above to see data</p>
          <p style={{ fontSize: '14px', color: '#999' }}>Try: AAPL, TSLA, GOOGL, MSFT</p>
        </div>
      )}
    </div>
  );
};

const styles = {
  container: {
    maxWidth: '1200px',
    margin: '0 auto',
    padding: '20px',
    fontFamily: 'Segoe UI, Tahoma, Geneva, Verdana, sans-serif',
  },
  title: {
    color: '#333',
    marginBottom: '30px',
    fontSize: '32px',
  },
  dateContainer: {
    display: 'flex',
    gap: '20px',
    marginBottom: '20px',
    alignItems: 'flex-end',
    flexWrap: 'wrap' as const,
  },
  updateButton: {
    padding: '10px 30px',
    fontSize: '16px',
    backgroundColor: '#28a745',
    color: 'white',
    border: 'none',
    borderRadius: '4px',
    cursor: 'pointer',
    height: '40px',
  },
  error: {
    backgroundColor: '#f8d7da',
    color: '#721c24',
    padding: '10px',
    borderRadius: '4px',
    marginBottom: '20px',
  },
  loading: {
    textAlign: 'center' as const,
    padding: '50px',
    color: '#666',
    fontSize: '18px',
  },
  emptyState: {
    textAlign: 'center' as const,
    padding: '50px',
    fontSize: '18px',
  },
  stats: {
    backgroundColor: '#e8f5e9',
    padding: '10px',
    borderRadius: '4px',
    marginBottom: '20px',
    color: '#2e7d32',
  },
};

export default App;