import { describe, expect, it } from 'vitest'
import { questions, topics } from './knowledge'

describe('Knowledge Base and understanding checks', () => {
  it('provides all requested Knowledge Base menus', () => {
    expect(topics.map((topic) => topic.title)).toEqual(expect.arrayContaining([
      'About this Project', 'Explain the Code', 'Term glossary', 'Tools & Frameworks',
    ]))
  })

  it('provides seven authored questions with a valid answer for every topic', () => {
    for (const topic of topics) {
      const items = questions(topic)
      expect(items).toHaveLength(7)
      for (const item of items) {
        expect(item.options).toHaveLength(5)
        expect(item.answer).toBeGreaterThanOrEqual(0)
        expect(item.answer).toBeLessThan(item.options.length)
        expect(item.options[item.answer]).toBe(topic.facts.find((fact) => fact.question === item.prompt)?.answer)
      }
    }
  })
})