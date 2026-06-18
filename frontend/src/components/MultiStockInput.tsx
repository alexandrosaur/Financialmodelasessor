// Multi-symbol input: type a ticker, press Enter/Add to add it as a chip.
// Chips can be removed individually. Prevents duplicates and uppercases input.

import React, { useState } from 'react';

interface MultiStockInputProps {
  symbols: string[];
  onChange: (symbols: string[]) => void;
  placeholder?: string;
}

const MultiStockInput: React.FC<MultiStockInputProps> = ({
  symbols,
  onChange,
  placeholder = 'Add a symbol (e.g. AAPL)',
}) => {
  const [draft, setDraft] = useState('');

  const addSymbol = () => {
    const clean = draft.trim().toUpperCase().replace(/\s+/g, '');
    if (!clean) return;
    if (symbols.includes(clean)) {
      setDraft('');
      return;
    }
    onChange([...symbols, clean]);
    setDraft('');
  };

  const removeSymbol = (sym: string) => {
    onChange(symbols.filter((s) => s !== sym));
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      addSymbol();
    } else if (e.key === 'Backspace' && draft === '' && symbols.length) {
      // Backspace on empty removes the last chip.
      onChange(symbols.slice(0, -1));
    }
  };

  return (
    <div className="field select-grow">
      <label>Symbols</label>
      <div
        className="input"
        style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', alignItems: 'center', minHeight: '38px', cursor: 'text' }}
        onClick={() => {
          const el = document.getElementById('multi-stock-input-field');
          el?.focus();
        }}
      >
        {symbols.map((sym) => (
          <span className="chip" key={sym}>
            {sym}
            <button
              type="button"
              className="chip-remove"
              onClick={(e) => {
                e.stopPropagation();
                removeSymbol(sym);
              }}
              aria-label={`Remove ${sym}`}
            >
              ×
            </button>
          </span>
        ))}
        <input
          id="multi-stock-input-field"
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={symbols.length ? '' : placeholder}
          style={{
            background: 'transparent',
            border: 'none',
            color: 'inherit',
            outline: 'none',
            flex: 1,
            minWidth: '120px',
            padding: '4px 0',
          }}
        />
        <button
          type="button"
          className="btn btn-secondary"
          style={{ padding: '4px 12px', fontSize: '12px' }}
          onClick={addSymbol}
        >
          Add
        </button>
      </div>
    </div>
  );
};

export default MultiStockInput;
