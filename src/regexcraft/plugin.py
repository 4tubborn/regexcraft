from beet import Function, FunctionTag
import interegular, json

# Ties go to the earlier rule. Prefixes of unfinished literals are colored too.

RULES = {
    # 空白字符
    "space": (r" +", "D4D4D4"),
    "breaks": (r"[\t\r\n]+", "D4D4D4"),

    # 注释
    "line": (r"#([ \t>!#][^\r\n]*)?|\.\.\.[^\r\n]*", "6A9955"),

    # 字符串
    "string": (r"\"([^\"\\\r\n]|\\.)*\"|'([^'\\\r\n]|\\.)*'", "CE9178"),
    # 宏参数
    "macro": (r"\$\([A-Za-z0-9_]+\)", "C586C0"),

    # 实体选择器
    "selector": (r"@[a-z]+", "4EC9B0"),

    # UUID
    "uuid": (r"[0-9a-fA-F]+(-[0-9a-fA-F]+){4}", "B5CEA8"),

    # 资源位置及标签
    "resource": (r"#?[a-z0-9_.-]+:[a-z0-9_./-]+", "4EC9B0"),

    # 相对坐标、局部坐标
    "coordinate": (r"[~^]([+-]?([0-9]+(\.[0-9]+)?|\.[0-9]+))?", "B5CEA8"),

    # 数字及 NBT 数字后缀
    "number": (r"[+-]?([0-9]+[bBsSlL]|([0-9]+(\.[0-9]+)?|\.[0-9]+)([eE][+-]?[0-9]+)?[fFdD]?)", "B5CEA8"),

    # 假名玩家
    "fakeplayer": (r"[#%$][A-Za-z0-9_.#%$-]+", "DCDCAA"),

    # 标识符
    "identifier": (r"[A-Za-z_][A-Za-z0-9_.#%$]*", "9CDCFE"),

    # 括号
    "bracket": (r"[(){}\[\]]", "FFD700"),

    # 运算符
    "operator": (r"\.\.|[<>!=+*/%-]=|><|[~^%?!+*<>\\/|&=.:,;$-]", "D4D4D4"),

    # 其他字符
    "other": (r"[\s\S]", "D4D4D4"),
}

WORDS = {
    # 命令
    **dict.fromkeys("""
        advancement attribute ban banlist bossbar clear
        clone damage data datapack debug defaultgamemode
        deop dialog difficulty effect enchant execute
        experience fetchprofile fill fillbiome forceload
        function gamemode gamerule give help item
        jfr kick kill list locate loot me msg op
        pardon particle perf place playsound publish
        random recipe reload return ride rotate
        save schedule scoreboard seed setblock
        setidletimeout setworldspawn spawnpoint spectate
        spreadplayers stop stopsound summon tag team
        teammsg teleport tell tellraw test tick time
        title tm tp transfer trigger version weather
        whitelist worldborder xp
    """.split(), "DCDCAA"),

    # execute 子命令
    **dict.fromkeys("""
        align anchored as at facing in positioned
        rotated on summon store if unless run
    """.split(), "C586C0"),

    # 条件及参数类型
    **dict.fromkeys("""
        block blocks biome dimension entity items
        loaded predicate score storage result success
        matches all masked feet eyes
    """.split(), "569CD6"),

    # scoreboard
    **dict.fromkeys("""
        objectives players add remove set reset
        enable operation get modify display
        setdisplay dummy trigger
    """.split(), "569CD6"),

    # data、item、loot 等子命令
    **dict.fromkeys("""
        merge append prepend insert from value
        string replace with mainhand offhand
        destroy keep hollow outline strict
        grant revoke only everything through
        until clear query push pop
    """.split(), "569CD6"),

    # 数据类型
    **dict.fromkeys("""
        byte short int long float double
    """.split(), "4EC9B0"),

    # 布尔值
    **dict.fromkeys("""
        true false True False
    """.split(), "569CD6"),

    # 实体选择器参数
    **dict.fromkeys("""
        x y z dx dy dz distance scores type
        name team limit sort level gamemode
        x_rotation y_rotation advancements nbt
    """.split(), "9CDCFE"),

    # 常量
    **dict.fromkeys("""
        nearest furthest random arbitrary
        survival creative adventure spectator
        peaceful easy normal hard
        force normal master music record
        hostile neutral player ambient voice
        nearest overworld
    """.split(), "4FC1FF"),
}

SPECIAL = {" ":"sp","\t":"tab","\n":"lf","\r":"cr",'"':"dq","\\":"bs"}
CHARS = list(map(chr, range(32,127)))+list("\t\r\n")
DEFAULT = ""

def compile_table():
    machines = [interegular.parse_pattern(p).to_fsm().reduce() for p,_ in RULES.values()]
    if any(f.initial in f.finals for f in machines):
        raise ValueError("Rules must consume at least one character")
    ids, labels, rows, todo = {}, {}, {}, []
    def intern(q):
        if all(x is None for x in q): return 0
        if q not in ids:
            label = next((k for k,f,x in zip(RULES,machines,q) if x in f.finals),None)
            sid = (len(ids)+1)*(1 if label else -1)
            ids[q] = sid
            if label: labels[sid] = label
            todo.append(q)
        return ids[q]
    starts = {"match":intern(tuple(f.initial for f in machines))}
    for i,name in enumerate(RULES):
        starts[name] = intern(tuple(f.initial if j==i else None for j,f in enumerate(machines)))
    for q in todo:
        rows[ids[q]] = {c:intern(tuple(f.map[x].get(f.alphabet[c]) if x is not None else None
                                      for f,x in zip(machines,q))) for c in CHARS+[DEFAULT]}
    return starts,labels,rows

def beet_default(ctx):
    def emit(name,*lines):
        ctx.data.functions["rc:"+name] = Function(list(lines))
    def dispatch(name, cases):
        """Balanced score dispatch; leaves still check exact state membership."""
        def build(path, items):
            if len(items) == 1:
                state, command = items[0]
                emit(path, f'execute if score #accept rc matches {state} run return run {command}')
                return
            middle = len(items) // 2
            build(path + "/lo", items[:middle])
            build(path + "/hi", items[middle:])
            emit(path,
                 f'execute if score #accept rc matches ..{items[middle-1][0]} run return run function rc:{path}/lo',
                 f'return run function rc:{path}/hi')
        if cases:
            build(name, sorted(cases.items()))
        else:
            emit(name)
    starts,labels,rows = compile_table()
    ctx.data.function_tags["minecraft:load"] = FunctionTag({"values":["rc:init"]})
    init = ["scoreboard objectives add rc dummy",
            "scoreboard players reset * rc.dfa",
            "scoreboard objectives add rc.dfa dummy",
            ]
    for s,row in rows.items():
        init.append(f"scoreboard players set #d{s} rc.dfa {row[DEFAULT]}")
        for c in CHARS:
            if row[c]!=row[DEFAULT]:
                init.append(f"scoreboard players set #h{s}.{SPECIAL.get(c,c)} rc.dfa {row[c]}")
    emit("init",*init)
    # Only explicit exceptions are stored. Score 0 can also be an explicit dead edge.
    # Use a separate success flag so that a missing edge can use its row default.
    emit("core/read",
         "$execute store success score #found rc store result score #next rc run scoreboard players get #h$(s).$(c) rc.dfa",
         "$execute if score #found rc matches 0 store result score #next rc run scoreboard players get #d$(s) rc.dfa")
    emit("core/scan",
         'execute if data storage rc:work {tail:""} run return 0',
         'data modify storage rc:work arg.c set string storage rc:work tail 0 1',
         # special chars
         'function rc:core/special',
         'execute store result storage rc:work arg.s int 1 run scoreboard players get #state rc',
         'function rc:core/read with storage rc:work arg',
         'execute if score #next rc matches 0 run return 0',
         'scoreboard players add #pos rc 1',
         'execute if score #next rc matches 1.. run scoreboard players operation #best rc = #pos rc',
         'execute if score #next rc matches 1.. run scoreboard players operation #accept rc = #next rc',
         'scoreboard players operation #state rc = #next rc',
         'data modify storage rc:work tail set string storage rc:work tail 1',
         'return run function rc:core/scan')
    emit("core/special",
         *(f'execute if data storage rc:work {{arg:{{c:{json.dumps(c)}}}}} run return run data modify storage rc:work arg.c set value "{key}"' for c,key in SPECIAL.items()),
         )
    emit("core/slice",
         '$data modify storage rc:work match set string storage rc:work src 0 $(end)',
         '$data modify storage rc:work rest set string storage rc:work src $(end)')
    emit("core/token",
         'data modify storage rc:work tail set from storage rc:work src',
         'data modify storage rc:work rest set from storage rc:work src',
         'data modify storage rc:work match set value ""',
         *(f"scoreboard players set #{k} rc 0" for k in ("pos","best","accept")),
         'function rc:core/scan',
         'execute if score #best rc matches 1.. store result storage rc:work arg.end int 1 run scoreboard players get #best rc',
         'execute if score #best rc matches 1.. run function rc:core/slice with storage rc:work arg')
    # Serialize the accepted type only at the public API boundary.
    emit("core/kind",
         'data modify storage rc:io kind set value "none"',
         'function rc:core/kinds')
    dispatch("core/kinds", {s: f'data modify storage rc:io kind set value "{name}"' for s,name in labels.items()})
    for name,start in starts.items():
        emit(name,
             'data modify storage rc:work src set value ""',
             'data modify storage rc:work src set from storage rc:io input',
             f'scoreboard players set #state rc {start}',
             'function rc:core/token',
             *(f'data modify storage rc:io {key} set from storage rc:work {key}' for key in ("match","rest")),
             'execute store result storage rc:io end int 1 run scoreboard players get #best rc',
             'function rc:core/kind',
             'return run scoreboard players get #best rc')
    emit("highlight",
         'data modify storage rc:io output set value {text:"",extra:[]}',
         'data modify storage rc:work src set value ""',
         'data modify storage rc:work src set from storage rc:io input',
         'function rc:core/paint',
         'execute unless data storage rc:io output.extra[0] run data remove storage rc:io output.extra')
    emit("core/paint",
         'execute if data storage rc:work {src:""} run return 0',
         f'scoreboard players set #state rc {starts["match"]}',
         'function rc:core/token',
         'execute if score #best rc matches 0 run return fail',
         'data modify storage rc:work part set value {text:""}',
         'data modify storage rc:work part.text set from storage rc:work match',
         'function rc:core/color',
         'data modify storage rc:io output.extra append from storage rc:work part',
         'data modify storage rc:work src set from storage rc:work rest',
         'return run function rc:core/paint')
    emit("core/paint_words",
        'data modify storage rc:work part.color set value "#' + RULES["identifier"][1] + '"',
        'data modify storage rc:work peek set value ""',
        'execute unless data storage rc:work {rest:""} run data modify storage rc:work peek set string storage rc:work rest 0 1',
        'execute if data storage rc:work {peek:"("} run return run data modify storage rc:work part.color set value "#DCDCAA"',
        *(f'execute if data storage rc:work {{match:"{k}"}} run return run data modify storage rc:work part.color set value "#{v}"' for k,v in WORDS.items()),
         )
    dispatch("core/color", {
        s: 'function rc:core/paint_words' if k == "identifier" else
        f'data modify storage rc:work part.color set value "#{RULES[k][1]}"'
        for s,k in labels.items()
    })
    emit("show",'tellraw @s {nbt:"output",storage:"rc:io",interpret:true}')
    emit("demo",'data modify storage rc:io input set value "int main(void) {\\n    /* demo */ int x = 42;\\n    return x; // hello\\n}"','function rc:highlight','function rc:show')
    emit("api",
         'execute unless data storage rc:io mode run return run function rc:highlight',
         *(f'execute if data storage rc:io {{mode:"{key}"}} run return run function rc:{key}' for key in ["highlight",*starts]),
         'return fail')

    
    cpy()

    
def cpy():
    import shutil

    shutil.copyfile(
        r"build\RegexCraft.zip",
        r"D:\PCL2\.minecraft\versions\1.21.11-fabric\saves\datapack test\datapacks\RegexCraft.zip"
    )