import React from 'react';
import { Outlet } from 'react-router-dom';
import { AppHeader } from './AppHeader';
import { Sidebar } from './Sidebar';

export const AppLayout: React.FC = () => {
  return (
    <div
      className="min-h-screen flex flex-col"
      style={{
        backgroundColor: 'var(--color-background)',
        minHeight: '100vh',
      }}
    >
      <AppHeader />
      <div className="flex flex-1">
        <Sidebar />
        <main
          className="flex-1 p-6 overflow-y-auto max-w-7xl mx-auto w-full"
          style={{
            padding: 'var(--space-6)',
            maxWidth: 'var(--container-max-width)',
          }}
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
};

export default AppLayout;