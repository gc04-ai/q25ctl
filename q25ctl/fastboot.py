from q25ctl.runner import CommandRunner, CommandExecutionError


def fastboot(runner: CommandRunner, args: list[str], **kwargs):
    return runner.run(["fastboot"] + args, **kwargs)


def get_version(runner: CommandRunner) -> str:
    try:
        result = fastboot(runner, ["--version"], check=True)
        return result.stdout.strip()
    except (CommandExecutionError, FileNotFoundError):
        return "not found"
