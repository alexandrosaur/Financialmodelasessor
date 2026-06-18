// App shell with tab navigation across the four tools.

import React, { useState } from 'react';
import SingleStockTab from './components/SingleStockTab';
import CompareTab from './components/CompareTab';
import ExploreTab from './components/ExploreTab';
import FormulaTab from './components/FormulaTab';

type TabId = 'single' | 'compare' | 'explore' | 'formula';

const TABS: { id: TabId; label: string }[] = [
  { id: 'single', label: 'Single Stock' },
  { id: 'compare', label: 'Compare' },
  { id: 'explore', label: 'Explore' },
  { id: 'formula', label: 'Formula' },
];

const App: React.FC = () => {
  const [tab, setTab] = useState<TabId>('single');

  return (
    <div className="app-shell">
      <header className="app-header">
        <h1 className="app-title">📈 Quant Dashboard</h1>
        <p className="app-subtitle">
          Retrospective research & backtesting tool for equity models
        </p>
      </header>

      <nav className="tab-bar">
        {TABS.map((t) => (
          <button
            key={t.id}
            className={`tab ${tab === t.id ? 'active' : ''}`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </nav>

      {tab === 'single' && <SingleStockTab />}
      {tab === 'compare' && <CompareTab />}
      {tab === 'explore' && <ExploreTab />}
      {tab === 'formula' && <FormulaTab />}
    </div>
  );
};

export default App;
