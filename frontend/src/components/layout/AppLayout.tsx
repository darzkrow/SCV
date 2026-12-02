import React from 'react';
import { Outlet } from 'react-router-dom';
import { AppHeader } from './AppHeader';
import { AppFooter } from './AppFooter';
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
        <div className="flex-1 flex flex-col min-w-0">
          <main className="flex-1 p-4 sm:p-6 overflow-y-auto w-full min-w-0">
            <Outlet />
          </main>
          <AppFooter />
        </div>
      </div>
    </div>
  );
};

export default AppLayout;