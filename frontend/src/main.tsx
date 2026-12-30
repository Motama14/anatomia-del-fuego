import { createRoot } from 'react-dom/client';
import { Historico } from './app/historico/Historico';
import 'maplibre-gl/dist/maplibre-gl.css';
import './styles.css';

createRoot(document.getElementById('root')!).render(<Historico />);
