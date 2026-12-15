import type { HTMLAttributes } from 'react'
import { cn } from '../../lib/cn'

interface CardProps extends HTMLAttributes<HTMLElement> {
  strong?: boolean
}

export function Card({ strong = false, className, children, ...props }: CardProps) {
  return (
    <section className={cn(strong ? 'panel-strong' : 'panel', className)} {...props}>
      {children}
    </section>
  )
}
