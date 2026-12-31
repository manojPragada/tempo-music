import { Loader2 } from "lucide-react";
import { Navigate, Route, Routes } from "react-router";
import LoginScreen from "./features/auth/LoginScreen";
import { useAuth } from "./features/auth/useAuth";
import Shell from "./features/shell/Shell";
import HomeScreen from "./features/home/HomeScreen";
import SearchScreen from "./features/search/SearchScreen";
import LibraryScreen from "./features/library/LibraryScreen";
import PlaylistScreen from "./features/library/PlaylistScreen";
import LikedScreen from "./features/library/LikedScreen";
import FollowingScreen from "./features/library/FollowingScreen";
import ArtistScreen from "./features/artist/ArtistScreen";
import AlbumScreen from "./features/album/AlbumScreen";

export default function App() {
  const { isLoading, isAuthenticated } = useAuth();

  if (isLoading) {
    return (
      <div className="grid min-h-dvh place-items-center bg-bg text-text-tertiary">
        <Loader2 className="animate-spin" />
      </div>
    );
  }

  if (!isAuthenticated) return <LoginScreen />;

  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<HomeScreen />} />
        <Route path="search" element={<SearchScreen />} />
        <Route path="library" element={<LibraryScreen />} />
        <Route path="liked" element={<LikedScreen />} />
        <Route path="following" element={<FollowingScreen />} />
        <Route path="artist/:id" element={<ArtistScreen />} />
        <Route path="album/:id" element={<AlbumScreen />} />
        <Route path="playlist/:id" element={<PlaylistScreen />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
