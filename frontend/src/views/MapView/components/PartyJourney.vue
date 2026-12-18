<script setup lang="ts">
import { computed } from 'vue'
import type { MapData } from '@/api/mapAPI'
import { formatSessionTime } from './mapGraph'

const props = defineProps<{ data: MapData }>()
const emit = defineEmits<{ 'select-location': [id: string] }>()
const names = computed(() => new Map(props.data.nodes.map((node) => [node.id, node.name])))
const moves = computed(() =>
  [...(props.data.journey ?? [])].sort((a, b) => a.timestamp - b.timestamp),
)
const legacy = computed(() => props.data.journey == null)
</script>

<template>
  <section class="party-journey" aria-label="Party’s journey">
    <h3>Party’s journey</h3>
    <p>Confirmed stops in session order. Times refer to the supporting transcript.</p>
    <p v-if="legacy" role="status">
      Regenerate the map to show the party’s journey for this saved session.
    </p>
    <p v-else-if="!moves.length" role="status">
      No confirmed party movement found. Planned trips are not shown as completed.
    </p>
    <ol v-else>
      <li v-for="move in moves" :key="move.id">
        <span class="session-time">{{ formatSessionTime(move.timestamp) }}</span>
        <div class="move-content">
          <div class="stops">
            <template v-if="move.source">
              <button
                v-if="names.has(move.source)"
                type="button"
                :aria-label="`Show ${names.get(move.source)} on the map`"
                @click="emit('select-location', move.source)"
              >
                {{ names.get(move.source) }}
              </button>
              <span v-else>Unknown location</span>
              <span aria-label="to">→</span>
            </template>
            <span v-else>Arrived at</span>
            <button
              v-if="names.has(move.target)"
              type="button"
              :aria-label="`Show ${names.get(move.target)} on the map`"
              @click="emit('select-location', move.target)"
            >
              {{ names.get(move.target) }}
            </button>
            <span v-else>Unknown location</span>
          </div>
          <details>
            <summary>Show evidence</summary>
            <blockquote>{{ move.evidence || 'No transcript excerpt available.' }}</blockquote>
          </details>
        </div>
      </li>
    </ol>
  </section>
</template>

<style scoped>
.party-journey {
  margin-top: 1rem;
  padding: 1rem;
  border: 1px solid #ad8150;
  border-radius: 6px;
  background: #f6e8c8;
  color: #422918;
  overflow-wrap: anywhere;
}
h3 {
  margin: 0;
  font:
    1.22rem Georgia,
    serif;
}
p {
  margin: 0.5rem 0;
  line-height: 1.5;
}
ol {
  padding-left: 1.8rem;
  margin-bottom: 0;
}
li {
  padding: 0.8rem 0;
  border-top: 1px solid #ad815066;
}
.session-time {
  font-variant-numeric: tabular-nums;
  font-size: 0.875rem;
}
.move-content {
  margin-top: 0.35rem;
}
.stops {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
}
button {
  min-height: 2.75rem;
  max-width: 100%;
  padding: 0.4rem 0.7rem;
  border: 1px solid #946b42;
  border-radius: 5px;
  color: inherit;
  background: #fff3d8;
  font: inherit;
  cursor: pointer;
  overflow-wrap: anywhere;
}
button:hover {
  background: #f0d5a4;
}
summary {
  margin-top: 0.6rem;
  cursor: pointer;
}
button:focus-visible,
summary:focus-visible {
  outline: 3px solid #783426;
  outline-offset: 2px;
}
blockquote {
  margin: 0.6rem 0;
  padding-left: 0.7rem;
  border-left: 2px solid #ad8150;
  white-space: pre-wrap;
}
</style>
