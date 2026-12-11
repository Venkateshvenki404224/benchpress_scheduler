<script setup lang="ts">
import { DialogRoot } from 'reka-ui'
import { toast } from 'vue-sonner'
</script>

<template>
  <div>
    <button @click="go">Go</button>
    <input v-model="name" />
    <textarea />
    <select><option>One</option></select>
    <dialog open />
    <a href="/book">Book</a>
    <RouterLink to="/scheduler">Home</RouterLink>
    <router-link to="/scheduler">Home</router-link>
    <component is="button" />
    <ul role="listbox"><li role="option" :tabindex="0">One</li></ul>
    <div tabindex="0" @click="open">Open</div>
    <span @click.stop="close">Close</span>
    <p :contenteditable="true" />
    <article v-html="body" />
    <UiButton variant="solid" />
    <UiButton :variant="danger ? 'outline-danger' : 'ghost'" />
  </div>
</template>
