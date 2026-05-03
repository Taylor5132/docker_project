import React from 'react';
import '../styles/SearchBar.css';

interface SearchBarProps {
  value: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

const SearchBar = ({ value, onChange }: SearchBarProps) => (
  <header className="search-header">
    <input 
      type="text" 
      placeholder="영화 검색..." 
      value={value} 
      onChange={onChange}
      className="search-input"
    />
  </header>
);

export default SearchBar;
