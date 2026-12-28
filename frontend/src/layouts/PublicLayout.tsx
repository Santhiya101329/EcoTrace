import React from 'react';
import { Outlet } from 'react-router-dom';
import { Navbar } from '../components/layout/Navbar';
import { Footer } from '../components/layout/Footer';
import { AiChatbot } from '../components/chatbot/AiChatbot';

export function PublicLayout() {
  return (
    <div className="min-h-screen flex flex-col bg-eco-bg">
      <Navbar />
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
      <AiChatbot />
    </div>
  );
}
