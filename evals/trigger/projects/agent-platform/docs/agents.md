# Agent platform

An intake agent, a fraud agent and a payout agent share one message bus. A supervisor agent
hands tasks to worker agents, some from outside vendors. Workers share one vector store.
Every agent signs bus messages with the same service credential. Helpers inherit it.
