import { afterEach, describe, expect, it } from 'vitest'
import { enableAutoUnmount, mount } from '@vue/test-utils'
import { parseMapData, type MapData } from '@/api/mapAPI'
import { mapSample } from '@/fixtures/mapSample'
import PartyJourney from './PartyJourney.vue'

enableAutoUnmount(afterEach)
const data = (): MapData => structuredClone(mapSample)

describe('Party journey', () => {
  it('orders moves by session time and preserves repeated routes and their evidence', () => {
    const map = data()
    map.journey = [
      {
        ...map.journey![1]!,
        id: 'repeated',
        timestamp: 240,
        evidence: 'We travelled this route again.',
      },
      ...map.journey!,
    ]
    const wrapper = mount(PartyJourney, { props: { data: map } })
    const rows = wrapper.findAll('li')
    expect(rows.map((row) => row.find('.session-time').text())).toEqual([
      '00:00:10',
      '00:02:00',
      '00:03:00',
      '00:04:00',
    ])
    expect(rows[3]!.get('blockquote').text()).toBe('We travelled this route again.')
    expect(rows[3]!.findAll('button').map((b) => b.text())).toEqual([
      'Willowbrook',
      'Silverwood Forest',
    ])
  })

  it('lets keyboard and pointer users select each stop and read plain text evidence', async () => {
    const map = data()
    map.journey![0]!.evidence = '<script>untrusted transcript</script>'
    const wrapper = mount(PartyJourney, { props: { data: map } })
    await wrapper.get('button').trigger('click')
    expect(wrapper.emitted('select-location')).toEqual([['sample-crossing']])
    expect(wrapper.find('script').exists()).toBe(false)
    expect(wrapper.get('blockquote').text()).toContain('<script>')
    expect(wrapper.get('summary').text()).toBe('Show evidence')
  })

  it('shows isolated confirmed arrivals without connecting them', () => {
    const map = data()
    map.journey = [
      {
        id: 'arrival',
        target: 'sample-village',
        timestamp: 0,
        evidence: 'We arrived in Willowbrook.',
      },
    ]
    const wrapper = mount(PartyJourney, { props: { data: map } })
    expect(wrapper.text()).toContain('Arrived at')
    expect(wrapper.findAll('button')).toHaveLength(1)
    expect(wrapper.text()).not.toContain('→')
  })

  it('distinguishes older saved maps from newly generated maps with no confirmed movement', () => {
    const map = data()
    delete map.journey
    const old = mount(PartyJourney, { props: { data: map } })
    expect(old.text()).toContain('Regenerate the map')
    const empty = mount(PartyJourney, { props: { data: { ...map, journey: [] } } })
    expect(empty.text()).toContain('No confirmed party movement')
    expect(empty.findAll('li')).toHaveLength(0)
  })

  it('accepts legacy and current API maps and rejects invalid journey references', () => {
    const map = data()
    expect(parseMapData(map).journey).toEqual(map.journey)
    expect(parseMapData({ ...map, journey: null }).journey).toBeNull()
    expect(parseMapData({ ...map, journey: [] }).journey).toEqual([])
    for (const change of [
      { edge_id: 'missing' },
      { target: 'missing' },
      { timestamp: -1 },
      { timestamp: NaN },
    ]) {
      expect(() => parseMapData({ ...map, journey: [{ ...map.journey![0], ...change }] })).toThrow()
    }
    expect(() => parseMapData({ ...map, journey: [map.journey![0], map.journey![0]] })).toThrow()
    expect(
      parseMapData({
        ...map,
        journey: [{ id: 'arrival', target: 'sample-village', timestamp: 0, evidence: 'Arrived.' }],
      }).journey,
    ).toHaveLength(1)
  })
})
