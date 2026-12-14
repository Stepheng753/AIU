import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import App from '../src/App';

vi.mock('../src/components/ui/ia-siri-chat', () => {
  return {
    VoiceChat: ({ statusText, onClick }: any) => (
      <button onClick={onClick} data-testid="mock-voice-chat">
        {statusText}
      </button>
    )
  };
});

describe('App Component Auth Unit Tests', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();

    // Mock HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext = vi.fn().mockReturnValue({
      fillRect: vi.fn(),
      clearRect: vi.fn(),
      getImageData: vi.fn(),
      putImageData: vi.fn(),
      createImageData: vi.fn(),
      setTransform: vi.fn(),
      drawImage: vi.fn(),
      save: vi.fn(),
      restore: vi.fn(),
      beginPath: vi.fn(),
      moveTo: vi.fn(),
      lineTo: vi.fn(),
      stroke: vi.fn(),
      fill: vi.fn(),
      arc: vi.fn(),
      closePath: vi.fn(),
    });

    window.scrollTo = vi.fn();
    Element.prototype.scrollIntoView = vi.fn();
  });

  it('should render the landing page by default', () => {
    render(<App />);

    expect(screen.getByRole('button', { name: 'Log In' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Request Access' })).toBeInTheDocument();
    expect(screen.queryByPlaceholderText('you@domain.com')).not.toBeInTheDocument();
  });

  it('should open the login card from the landing page', () => {
    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: 'Log In' }));

    expect(screen.getByPlaceholderText('you@domain.com')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('••••••••')).toBeInTheDocument();
  });

  it('should open the registration view from the landing page', () => {
    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: 'Request Access' }));

    expect(screen.getByPlaceholderText('John Doe')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Request Access' })).toBeInTheDocument();
  });
});
