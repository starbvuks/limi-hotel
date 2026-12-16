import identity from 'virtual:identity'

// One normal client per login. Only the staff client can join property grants.
export default {
  mixins: [identity],
  props: { site: Object, kind: String },
  emits: ['ready'],
  data() {
    return { current: this.site }
  },
  mounted() {
    this.$emit('ready', this)
  },
  methods: {
    async enter(username, code = '', setup = false) {
      this.username = username
      this.code = code
      try {
        await this.authenticate(setup || !!code, setup)
        if (this.person && this.person.role !== this.kind) {
          await this.signOut()
          this.error = 'Use the ' + this.kind + ' account for this step.'
        }
      } finally {
        this.code = ''
      }
    },
    onVisibility() {
      if (this.kind === 'staff') return identity.methods.onVisibility.call(this)
      if (!document.hidden && this.person)
        this.refresh().catch((err) => {
          this.error = err.message
        })
    },
  },
  render() {
    return null
  },
}
