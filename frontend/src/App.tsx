import { Loader2 } from "lucide-react";
import LoginScreen from "./features/auth/LoginScreen";
import { useAuth } from "./features/auth/useAuth";
import Shell from "./features/shell/Shell";

export default function App() {
  const { isLoading, isAuthenticated } = useAuth();

  if (isLoading) {
    return (
      <div className="grid min-h-dvh place-items-center bg-bg text-text-tertiary">
        <Loader2 className="animate-spin" />
      </div>
    );
  }

  return isAuthenticated ? <Shell /> : <LoginScreen />;
}
