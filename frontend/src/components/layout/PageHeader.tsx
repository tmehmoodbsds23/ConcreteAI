import type { ReactNode } from 'react'
import { motion } from 'framer-motion'

export function PageHeader({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string
  title: string
  description: string
  action?: ReactNode
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
      className="mb-7 flex flex-col gap-5 border-b border-slate-800/70 pb-6 lg:flex-row lg:items-end lg:justify-between"
    >
      <div className="max-w-3xl">
        <p className="eyebrow mb-2.5">{eyebrow}</p>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-50 sm:text-3xl lg:text-[34px] lg:leading-tight">
          {title}
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-400 sm:text-[15px]">
          {description}
        </p>
      </div>
      {action && <div className="flex flex-wrap items-center gap-2">{action}</div>}
    </motion.div>
  )
}
