"""Receiver: the IL helpers of the HIDMaestro backend (rx_hm) - small .NET methods emitted at load time, and HMError.

pythonnet cannot pass a ref struct (ReadOnlySpan<T>) or an `in` struct, and building a .NET struct field by field costs a call per
field. Each helper here emits one DynamicMethod that does the .NET side in one delegate call from Python:

  submit_delegate   (controller, pointer, length) -> SubmitRawReport(new ReadOnlySpan<byte>(ptr, len)): the hot path of every report
  memcopy_delegate  (memory, pointer, capacity) -> copies a ReadOnlyMemory<byte> (output packets, audio) into a fixed buffer
  state_delegates   (fill, submit) over rx_xbox.build_state's native block -> SubmitState(in HMGamepadState) for the Xbox 360 pad
  touch_delegate    SubmitTouch(new ReadOnlySpan<HMTouchContact>(...), buttons) for the precision touchpad (rx_ptp)
  mouse_delegate    SubmitMouse(in HMMouseState) for the HID mouse (rx_hidmouse)

All of them take the pythonnet `clr` module and the HIDMaestro types, so they import on Linux without .NET; tests/test_hm_il.py
runs them on a real CoreCLR when one is installed.
"""
from collections.abc import Callable, Sequence
from typing import Any

import rx_xbox


class HMError(Exception):
    """HIDMaestro unavailable.

    Missing = no DLL (in auto mode an ordinary situation, no warning); need_dotnet = no .NET 10 (the window offers to
    install it).
    """

    def __init__(self, msg: str, missing: bool = False, need_dotnet: bool = False) -> None:
        """Keep the message and the two flags the window looks at."""
        super().__init__(msg)
        self.missing, self.need_dotnet = missing, need_dotnet


def submit_delegate(clr: Any, ctrl_type: Any) -> Callable[[Any, Any, int], None]:
    """A delegate (controller, IntPtr, int).

    SubmitRawReport(new ReadOnlySpan<byte>((void*)ptr, len)) built as an IL method. pythonnet does not pass bytes /
    arrays as a ReadOnlySpan, so without this delegate there is no way to send a report.
    """
    try:
        from System import Action, Array, Byte, Int32, IntPtr, Type, Void
        from System.Reflection.Emit import DynamicMethod, OpCodes
        t_byte, t_int, t_ptr = clr.GetClrType(Byte), clr.GetClrType(Int32), clr.GetClrType(IntPtr)
        t_ctrl = clr.GetClrType(ctrl_type)
        span = t_byte.Assembly.GetType("System.ReadOnlySpan`1").MakeGenericType(t_byte)
        ctor = span.GetConstructor(Array[Type]([clr.GetClrType(Void).MakePointerType(), t_int]))
        meth = t_ctrl.GetMethod("SubmitRawReport", Array[Type]([span]))
        if ctor is None or meth is None:
            raise HMError("SubmitRawReport(ReadOnlySpan<byte>) not found in this HIDMaestro version")
        dm = DynamicMethod("dsbridge_submit_raw", clr.GetClrType(Void), Array[Type]([t_ctrl, t_ptr, t_int]), t_ctrl.Module, True)
        il = dm.GetILGenerator()
        for op in (OpCodes.Ldarg_0, OpCodes.Ldarg_1, OpCodes.Ldarg_2):
            il.Emit(op)
        il.Emit(OpCodes.Newobj, ctor)
        il.Emit(OpCodes.Callvirt, meth)
        il.Emit(OpCodes.Ret)
        fn = dm.CreateDelegate(clr.GetClrType(Action[ctrl_type, IntPtr, Int32]))
        return getattr(fn, "Invoke", fn)
    except HMError:
        raise
    except Exception as e:      # any reflection / IL error becomes a readable backend error
        raise HMError(f"cannot bind SubmitRawReport: {e!r}") from e


def memcopy_delegate(clr: Any) -> Callable[[Any, Any, int], int]:
    """A delegate (ReadOnlyMemory<byte>, IntPtr, int) -> int built as an IL method.

    Copies min(memory length, capacity) bytes from the memory to the pointer and returns that count. The audio callback and the
    output packets (HMOutputPacket.Data) of HIDMaestro hand over a ReadOnlyMemory<byte>; its Span (a ref struct) cannot be used
    from pythonnet, so the copy is one delegate call instead of a .NET read per byte. Needs no allocation on the Python side.
    """
    try:
        from System import Array, Byte, Int32, IntPtr, Math, Type, Void
        from System.Reflection.Emit import DynamicMethod, OpCodes
        core = clr.GetClrType(Byte).Assembly
        t_byte, t_int, t_ptr = clr.GetClrType(Byte), clr.GetClrType(Int32), clr.GetClrType(IntPtr)
        mem_t = core.GetType("System.ReadOnlyMemory`1").MakeGenericType(t_byte)
        ro_t = core.GetType("System.ReadOnlySpan`1").MakeGenericType(t_byte)
        span_t = core.GetType("System.Span`1").MakeGenericType(t_byte)
        get_span = mem_t.GetProperty("Span").GetGetMethod()
        get_len = ro_t.GetProperty("Length").GetGetMethod()
        slice_ = ro_t.GetMethod("Slice", Array[Type]([t_int, t_int]))
        copy_to = ro_t.GetMethod("CopyTo", Array[Type]([span_t]))
        span_ctor = span_t.GetConstructor(Array[Type]([clr.GetClrType(Void).MakePointerType(), t_int]))
        vmin = clr.GetClrType(Math).GetMethod("Min", Array[Type]([t_int, t_int]))
        func_t = core.GetType("System.Func`4").MakeGenericType(Array[Type]([mem_t, t_ptr, t_int, t_int]))
        if None in (get_span, get_len, slice_, copy_to, span_ctor, vmin):
            raise HMError("ReadOnlyMemory / Span members not found in this .NET runtime")
        dm = DynamicMethod("dsbridge_memcopy", t_int, Array[Type]([mem_t, t_ptr, t_int]), mem_t.Module, True)
        il = dm.GetILGenerator()
        mem, src, n, part = il.DeclareLocal(mem_t), il.DeclareLocal(ro_t), il.DeclareLocal(t_int), il.DeclareLocal(ro_t)
        # the structs are used through their addresses (ldloca): an instance call on a struct needs a managed pointer
        il.Emit(OpCodes.Ldarg_0)
        il.Emit(OpCodes.Stloc, mem)
        il.Emit(OpCodes.Ldloca, mem)
        il.Emit(OpCodes.Call, get_span)                 # src = mem.Span
        il.Emit(OpCodes.Stloc, src)
        il.Emit(OpCodes.Ldloca, src)
        il.Emit(OpCodes.Call, get_len)
        il.Emit(OpCodes.Ldarg_2)
        il.Emit(OpCodes.Call, vmin)                     # n = Math.Min(src.Length, capacity)
        il.Emit(OpCodes.Stloc, n)
        il.Emit(OpCodes.Ldloca, src)
        il.Emit(OpCodes.Ldc_I4_0)
        il.Emit(OpCodes.Ldloc, n)
        il.Emit(OpCodes.Call, slice_)                   # part = src.Slice(0, n): CopyTo throws when the target is shorter
        il.Emit(OpCodes.Stloc, part)
        il.Emit(OpCodes.Ldloca, part)
        il.Emit(OpCodes.Ldarg_1)
        il.Emit(OpCodes.Ldloc, n)
        il.Emit(OpCodes.Newobj, span_ctor)              # new Span<byte>(pointer, n), as in submit_delegate
        il.Emit(OpCodes.Call, copy_to)
        il.Emit(OpCodes.Ldloc, n)
        il.Emit(OpCodes.Ret)
        fn = dm.CreateDelegate(func_t)
        return getattr(fn, "Invoke", fn)
    except HMError:
        raise
    except Exception as e:      # any reflection / IL error becomes a readable backend error
        raise HMError(f"cannot bind the audio copy: {e!r}") from e


def axis_keys(profile: Any) -> tuple[Any, ...]:
    """The HMAxis keys a profile reads its six simple slots from: (left X, left Y, right X, right Y, left trigger, right trigger).

    Asked from HMGamepadStateHelpers.StandardAxes with six distinct values, so the profile's own layout (Vx / Vy triggers on the
    Xbox 360 profiles, Z / Rz right stick on Sony's) decides, not a table here.

    Raises:
        HMError: The answer does not hold six distinct keys.
    """
    from HIDMaestro import HMGamepadStateHelpers
    probe = (0.125, 0.25, 0.375, 0.5, 0.625, 0.75)        # exact in a float32: matched back by value
    axes = HMGamepadStateHelpers.StandardAxes(profile, *probe)
    by_value = {round(float(kv.Value), 3): kv.Key for kv in axes}
    keys = tuple(by_value.get(v) for v in probe)
    if None in keys:
        raise HMError(f"StandardAxes of '{profile.Id}' gave no key for every slot ({sorted(by_value)})")
    return keys


def _emit_fill(clr: Any, t_ctrl: Any, t_ptr: Any, t_dict: Any, keys: Sequence[Any]) -> Any:
    """The fill IL method: (pointer, axes) -> HMGamepadState read from rx_xbox.build_state's block (see state_delegates)."""
    from HIDMaestro import HMGamepadState
    from System import Array, Int32, Type
    from System.Reflection.Emit import DynamicMethod, OpCodes
    t_state = clr.GetClrType(HMGamepadState)
    set_item = t_dict.GetMethod("set_Item")
    f_axes, f_buttons, f_hat = (t_state.GetField(n) for n in ("Axes", "Buttons", "Hat"))
    if None in (set_item, f_axes, f_buttons, f_hat):
        raise HMError("HMGamepadState.Axes / Buttons / Hat not found in this HIDMaestro version")
    fill = DynamicMethod("dsbridge_fill_state", t_state, Array[Type]([t_ptr, t_dict]), t_ctrl.Module, True)
    il = fill.GetILGenerator()
    st = il.DeclareLocal(t_state)
    il.Emit(OpCodes.Ldloca, st)
    il.Emit(OpCodes.Initobj, t_state)                   # a zeroed state: no touch / motion / nullable hat forms
    il.Emit(OpCodes.Ldloca, st)
    il.Emit(OpCodes.Ldarg_1)
    il.Emit(OpCodes.Stfld, f_axes)
    for i, key in enumerate(keys):                      # axes[key] = *(float*)(pointer + 4 i)
        il.Emit(OpCodes.Ldarg_1)
        il.Emit(OpCodes.Ldc_I4, Int32(int(key)))
        il.Emit(OpCodes.Ldarg_0)
        il.Emit(OpCodes.Ldc_I4, Int32(4 * i))
        il.Emit(OpCodes.Add)
        il.Emit(OpCodes.Ldind_R4)
        il.Emit(OpCodes.Callvirt, set_item)
    for field, offset, load in ((f_buttons, rx_xbox.STATE_BUTTONS, OpCodes.Ldind_U4), (f_hat, rx_xbox.STATE_HAT, OpCodes.Ldind_U1)):
        il.Emit(OpCodes.Ldloca, st)
        il.Emit(OpCodes.Ldarg_0)
        il.Emit(OpCodes.Ldc_I4, Int32(offset))
        il.Emit(OpCodes.Add)
        il.Emit(load)
        il.Emit(OpCodes.Stfld, field)
    il.Emit(OpCodes.Ldloc, st)
    il.Emit(OpCodes.Ret)
    return fill


def state_delegates(clr: Any, ctrl_type: Any, keys: Sequence[Any]) -> tuple[Callable[[Any, Any], Any], Callable[[Any, Any, Any], None]]:
    """Two IL methods over the native state block of rx_xbox.build_state: (fill, submit).

    fill(pointer, axes) -> HMGamepadState: axes[keys[i]] = the i-th float, Buttons = the uint32 at STATE_BUTTONS, Hat = the
    byte at STATE_HAT, Axes = the dictionary (reused: SubmitState copies what it keeps). submit(controller, pointer, axes) calls
    fill and then controller.SubmitState(in state) - the state lives on the .NET stack, so nothing is allocated per report.
    fill is separate so tests can read the state without a driver.

    Raises:
        HMError: A member is missing in this HIDMaestro version, or emitting the IL failed.
    """
    try:
        from HIDMaestro import HMAxis, HMGamepadState
        from System import Action, Array, IntPtr, Single, Type, Void
        from System.Collections.Generic import Dictionary
        from System.Reflection.Emit import DynamicMethod, OpCodes
        t_ctrl, t_state, t_ptr = clr.GetClrType(ctrl_type), clr.GetClrType(HMGamepadState), clr.GetClrType(IntPtr)
        t_dict = clr.GetClrType(Dictionary[HMAxis, Single])
        submit = t_ctrl.GetMethod("SubmitState", Array[Type]([t_state.MakeByRefType()]))
        if submit is None:
            raise HMError("SubmitState(in HMGamepadState) not found in this HIDMaestro version")
        fill = _emit_fill(clr, t_ctrl, t_ptr, t_dict, keys)
        send = DynamicMethod("dsbridge_submit_state", clr.GetClrType(Void), Array[Type]([t_ctrl, t_ptr, t_dict]), t_ctrl.Module, True)
        il = send.GetILGenerator()
        st = il.DeclareLocal(t_state)
        il.Emit(OpCodes.Ldarg_1)
        il.Emit(OpCodes.Ldarg_2)
        il.Emit(OpCodes.Call, fill)
        il.Emit(OpCodes.Stloc, st)
        il.Emit(OpCodes.Ldarg_0)
        il.Emit(OpCodes.Ldloca, st)                     # `in` = a managed pointer to the local
        il.Emit(OpCodes.Callvirt, submit)
        il.Emit(OpCodes.Ret)
        func_t = clr.GetClrType(IntPtr).Assembly.GetType("System.Func`3").MakeGenericType(Array[Type]([t_ptr, t_dict, t_state]))
        fill_fn = fill.CreateDelegate(func_t)
        send_fn = send.CreateDelegate(clr.GetClrType(Action[ctrl_type, IntPtr, Dictionary[HMAxis, Single]]))
        return getattr(fill_fn, "Invoke", fill_fn), getattr(send_fn, "Invoke", send_fn)
    except HMError:
        raise
    except Exception as e:      # any reflection / IL error becomes a readable backend error
        raise HMError(f"cannot bind SubmitState: {e!r}") from e


def touch_delegate(clr: Any, ctrl_type: Any, contact_type: Any, buttons_type: Any) -> Callable[[Any, Any, int, Any], None]:
    """A delegate (controller, HMTouchContact[], count, buttons) built as an IL method.

    SubmitTouch(new ReadOnlySpan<HMTouchContact>(array, 0, count), buttons): the span is a ref struct pythonnet cannot pass.
    """
    from System import Action, Array, Int32, Type, Void
    from System.Reflection.Emit import DynamicMethod, OpCodes
    t_ctrl, t_item, t_buttons = clr.GetClrType(ctrl_type), clr.GetClrType(contact_type), clr.GetClrType(buttons_type)
    t_int, t_array = clr.GetClrType(Int32), t_item.MakeArrayType()
    span = clr.GetClrType(Int32).Assembly.GetType("System.ReadOnlySpan`1").MakeGenericType(t_item)
    ctor = span.GetConstructor(Array[Type]([t_array, t_int, t_int]))
    meth = t_ctrl.GetMethod("SubmitTouch", Array[Type]([span, t_buttons]))
    if ctor is None or meth is None:
        raise HMError("SubmitTouch not found in this HIDMaestro version")
    dm = DynamicMethod("dsbridge_submit_touch", clr.GetClrType(Void), Array[Type]([t_ctrl, t_array, t_int, t_buttons]),
                       t_ctrl.Module, True)
    il = dm.GetILGenerator()
    il.Emit(OpCodes.Ldarg_0)
    il.Emit(OpCodes.Ldarg_1)
    il.Emit(OpCodes.Ldc_I4_0)
    il.Emit(OpCodes.Ldarg_2)
    il.Emit(OpCodes.Newobj, ctor)
    il.Emit(OpCodes.Ldarg_3)
    il.Emit(OpCodes.Callvirt, meth)
    il.Emit(OpCodes.Ret)
    fn = dm.CreateDelegate(clr.GetClrType(Action[ctrl_type, Array[contact_type], Int32, buttons_type]))
    return getattr(fn, "Invoke", fn)


def mouse_delegate(clr: Any, ctrl_type: Any, state_type: Any) -> Callable[[Any, Any], None]:
    """A delegate (controller, HMMouseState) built as an IL method: SubmitMouse(in HMMouseState).

    The parameter is an `in` (by-reference) struct, which pythonnet does not match to a plain value; the IL method takes the
    struct by value and passes its address.

    Raises:
        HMError: This HIDMaestro has no SubmitMouse(in HMMouseState).
    """
    from System import Action, Array, Byte, Type, Void
    from System.Reflection.Emit import DynamicMethod, OpCodes
    t_ctrl, t_state = clr.GetClrType(ctrl_type), clr.GetClrType(state_type)
    meth = t_ctrl.GetMethod("SubmitMouse", Array[Type]([t_state.MakeByRefType()]))
    if meth is None:
        raise HMError("SubmitMouse not found in this HIDMaestro version")
    dm = DynamicMethod("dsbridge_submit_mouse", clr.GetClrType(Void), Array[Type]([t_ctrl, t_state]), t_ctrl.Module, True)
    il = dm.GetILGenerator()
    il.Emit(OpCodes.Ldarg_0)
    il.Emit(OpCodes.Ldarga_S, Byte(1))
    il.Emit(OpCodes.Callvirt, meth)
    il.Emit(OpCodes.Ret)
    fn = dm.CreateDelegate(clr.GetClrType(Action[ctrl_type, state_type]))
    return getattr(fn, "Invoke", fn)
