import React, { useState, useEffect } from 'react';

export default function App() {
  const [currentTime, setCurrentTime] = useState<string>('');

  useEffect(() => {
    const updateTime = () => {
      // Hora configurada en formato 12 horas (hh:mm:ss AM/PM) zona America/Caracas
      const now = new Date();
      const formatted = new Intl.DateTimeFormat('es-VE', {
        timeZone: 'America/Caracas',
        hour: 'numeric',
        minute: 'numeric',
        second: 'numeric',
        hour12: true,
      }).format(now);
      setCurrentTime(formatted);
    };

    updateTime();
    const timer = setInterval(updateTime, 1000);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="min-h-screen flex flex-col justify-between p-6">
      <header className="flex justify-between items-center border-b border-slate-200 pb-4">
        <div>
          <h1 className="text-2xl font-bold text-blue-900 tracking-tight">
            SCGV · Hidroven
          </h1>
          <p className="text-sm text-slate-500 font-medium">
            Sistema de Control y Gestión de Visitantes
          </p>
        </div>
        <div className="text-right">
          <span className="text-xs uppercase font-semibold text-slate-400 block tracking-wider">
            Hora Oficial (Caracas)
          </span>
          <span className="text-lg font-mono font-bold text-slate-800">
            {currentTime || 'Cargando...'}
          </span>
        </div>
      </header>

      <main className="my-auto max-w-xl mx-auto w-full text-center py-12 bg-white rounded-2xl shadow-sm border border-slate-100 p-8">
        <div className="w-16 h-16 bg-blue-50 text-blue-600 rounded-full flex items-center justify-center mx-auto mb-4 text-2xl font-bold">
          ✓
        </div>
        <h2 className="text-xl font-bold text-slate-800 mb-2">
          Proyecto Base Inicializado
        </h2>
        <p className="text-slate-600 text-sm mb-6 leading-relaxed">
          Frontend React 18 (Vite + TypeScript), Backend Django 5 con Row-Level Security y Microservicio de Alertas en Rust listos para operar.
        </p>
        <div className="grid grid-cols-2 gap-3 text-left text-xs bg-slate-50 p-4 rounded-xl border border-slate-100 font-mono text-slate-600">
          <div><span className="font-semibold text-slate-800">Zona Horaria:</span> America/Caracas</div>
          <div><span className="font-semibold text-slate-800">Formato Hora:</span> 12 Horas (AM/PM)</div>
          <div><span className="font-semibold text-slate-800">Idioma:</span> Español (es-VE)</div>
          <div><span className="font-semibold text-slate-800">Seguridad:</span> RLS + AES-256</div>
        </div>
      </main>

      <footer className="text-center text-xs text-slate-400 border-t border-slate-200 pt-4">
        SCGV v2.0 · Plataforma Segura Multi-Entidad · Hidroven 2026
      </footer>
    </div>
  );
}
