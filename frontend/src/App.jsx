import { BrowserRouter, Route, Routes } from 'react-router-dom';

function PlaceholderHome() {
  return (
    <main className="min-h-screen bg-slate-50 text-slate-900 flex items-center justify-center p-6">
      <div className="bg-white border border-slate-200 rounded-2xl p-6 max-w-md w-full text-center">
        <h1 className="text-xl font-semibold">
          Employee Leave Management System
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Frontend scaffold is running.
        </p>
      </div>
    </main>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<PlaceholderHome />} />
      </Routes>
    </BrowserRouter>
  );
}
