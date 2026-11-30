import { Footer } from './Footer';

// The app shell. Stories add their screens here, starting with ST-11 (open a room and invite others).
export function App() {
  return (
    <div className="app">
      <header className="appbar">
        <h1>Business travel</h1>
        <span className="demo-badge">Demo</span>
      </header>
      <main>
        <p className="hint">Demo app with invented data. Rooms and seats arrive with the first story.</p>
      </main>
      <Footer />
    </div>
  );
}
