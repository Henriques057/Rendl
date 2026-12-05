"""Ponto de entrada do agente REND.

Exporta `agent` para o CLI (`uv run --env-file .env agents chat`) e
corre um chat local quando executado diretamente.
"""

from rend.agente import agent

__all__ = ["agent"]


if __name__ == "__main__":
    import asyncio

    from mistralai import agents

    async def principal() -> None:
        async with agents.local_runtime():
            session = await agent.start_session()
            print("A falar com o Negociador REND. Ctrl+D para sair.")
            print("(Aprovações de envio ficam em aberto no modo local: usa o servidor.)")
            while True:
                try:
                    mensagem = input("> ")
                except EOFError:
                    break
                estado = await session.run(mensagem)
                if isinstance(estado, agents.Blocked):
                    for callback in estado.callbacks:
                        print(f"[aprovação pendente] {callback.title}")
                    if estado.text:
                        print(estado.text)
                else:
                    print(estado.text)

    asyncio.run(principal())
