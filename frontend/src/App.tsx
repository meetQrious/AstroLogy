import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import {
  fetchCurrentUser,
  getStoredToken,
  logoutUser,
  setOnSessionExpired,
  setStoredToken,
} from "./api/client";
import { AuthPage } from "./components/AuthPage";
import { CosmicLoader } from "./components/astro/CosmicLoader";
import { Starfield } from "./components/astro/Starfield";
import { DashboardPage } from "./components/DashboardPage";
import { HoroscopePage } from "./components/HoroscopePage";
import { KundaliWorkspace } from "./components/KundaliWorkspace";
import { MatchPage } from "./components/MatchPage";
import { PanchangPage } from "./components/PanchangPage";
import { ToolsPage } from "./components/ToolsPage";
import { Toaster } from "./components/ui/Toaster";
import type { UserProfile } from "./types";

export function App() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);

  const loadUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setCheckingAuth(false);
      return;
    }

    try {
      const profile = await fetchCurrentUser();
      setUser(profile);
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setCheckingAuth(false);
    }
  }, []);

  useEffect(() => {
    void loadUser();
  }, [loadUser]);

  useEffect(() => {
    setOnSessionExpired(() => {
      setUser(null);
    });
    return () => setOnSessionExpired(null);
  }, []);

  function handleLogout() {
    void logoutUser();
    setUser(null);
  }

  return (
    <>
      <Starfield />
      <Toaster position="top-center" />
      {checkingAuth ? (
        <main className="flex min-h-screen items-center justify-center p-6">
          <CosmicLoader compact label="Opening AstroLogy" />
        </main>
      ) : (
        <BrowserRouter>
          <Routes>
            <Route
              path="/login"
              element={
                user ? <Navigate to="/profiles" replace /> : <AuthPage onAuthenticated={loadUser} />
              }
            />
            <Route
              path="/profiles"
              element={
                user ? (
                  <DashboardPage user={user} onLogout={handleLogout} />
                ) : (
                  <Navigate to="/login" replace />
                )
              }
            />
            <Route
              path="/kundli/:profileId"
              element={
                user ? (
                  <KundaliWorkspace user={user} onLogout={handleLogout} />
                ) : (
                  <Navigate to="/login" replace />
                )
              }
            />
            <Route
              path="/match"
              element={
                user ? (
                  <MatchPage user={user} onLogout={handleLogout} />
                ) : (
                  <Navigate to="/login" replace />
                )
              }
            />
            <Route
              path="/match/:matchId"
              element={
                user ? (
                  <MatchPage user={user} onLogout={handleLogout} />
                ) : (
                  <Navigate to="/login" replace />
                )
              }
            />
            <Route
              path="/horoscope"
              element={
                user ? (
                  <HoroscopePage user={user} onLogout={handleLogout} />
                ) : (
                  <Navigate to="/login" replace />
                )
              }
            />
            <Route
              path="/panchang"
              element={
                user ? (
                  <PanchangPage user={user} onLogout={handleLogout} />
                ) : (
                  <Navigate to="/login" replace />
                )
              }
            />
            <Route
              path="/tools"
              element={
                user ? (
                  <ToolsPage user={user} onLogout={handleLogout} />
                ) : (
                  <Navigate to="/login" replace />
                )
              }
            />
            <Route
              path="/tools/:toolTab"
              element={
                user ? (
                  <ToolsPage user={user} onLogout={handleLogout} />
                ) : (
                  <Navigate to="/login" replace />
                )
              }
            />
            <Route
              path="/"
              element={<Navigate to={user ? "/profiles" : "/login"} replace />}
            />
            <Route path="*" element={<Navigate to={user ? "/profiles" : "/login"} replace />} />
          </Routes>
        </BrowserRouter>
      )}
    </>
  );
}
