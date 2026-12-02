import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Card } from './Card';

describe('Card component', () => {
  it('renders children correctly', () => {
    render(<Card>Test content</Card>);
    expect(screen.getByText('Test content')).toBeInTheDocument();
  });

  it('applies custom className to card wrapper', () => {
    render(<Card className="custom-class">Content</Card>);
    const card = screen.getByText('Content').closest('.card');
    expect(card).toHaveClass('custom-class');
  });

  it('applies inline styles to card wrapper', () => {
    render(<Card style={{ borderColor: 'red' }}>Content</Card>);
    const card = screen.getByText('Content').closest('.card');
    expect(card).toHaveStyle({ borderColor: 'red' });
  });
});