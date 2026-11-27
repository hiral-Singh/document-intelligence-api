import type { ReactNode } from "react";
import { LoaderCircle } from "lucide-react";
import { Navigate, useLocation } from "react-router-dom";

import { useAuth } from "./AuthContext";

interface RouteGuardProps {
  children: ReactNode;
}

function AuthenticationLoading() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 text-slate-600">
      <div className="flex items-center gap-3" role="status">
        <LoaderCircle className="animate-spin text-indigo-600" size={20} />
        <span className="text-sm font-medium">Restoring your session…</span>
      </div>
    </main>
  );
}

export function ProtectedRoute({ children }: RouteGuardProps) {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "initializing") {
    return <AuthenticationLoading />;
  }

  if (status === "unauthenticated") {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return children;
}

export function PublicOnlyRoute({ children }: RouteGuardProps) {
  const { status } = useAuth();

  if (status === "initializing") {
    return <AuthenticationLoading />;
  }

  if (status === "authenticated") {
    return <Navigate to="/app" replace />;
  }

  return children;
}