{ QuietPCB for Altium Designer DelphiScript. No auto-run, file save or AD launch.
  Public commands: ExportSnapshot, LocateRef, ApplyPlan, GenerateLocalOutJob. }

function ActiveBoardPath(B : IPCB_Board) : String;
begin
    Result := '';
    if B = nil then Exit;
    if UpperCase(ExtractFileExt(B.FileName)) <> '.PCBDOC' then Exit;
    if not FileExists(B.FileName) then Exit;
    if GetWorkspace.DM_FocusedDocument = nil then Exit;
    if UpperCase(GetWorkspace.DM_FocusedDocument.DM_FullPath) <> UpperCase(B.FileName) then Exit;
    Result := B.FileName + '.snapshot';
end;

function EscapeText(S : WideString) : String;
var I, N : Integer;
begin
    Result := '';
    for I := 1 to Length(S) do begin
        N := Ord(S[I]);
        if (N < 32) or (N > 126) or (N = 92) then
            Result := Result + '\u' + IntToHex(N, 4)
        else Result := Result + S[I];
    end;
end;

function Q(S : WideString) : String;
begin
    Result := '"' + StringReplace(EscapeText(S), '"', '""', MkSet(rfReplaceAll)) + '"';
end;

function Num(X : Double) : String;
begin
    Result := StringReplace(FormatFloat('0.########', X), ',', '.', MkSet(rfReplaceAll));
end;

function MM(X : TCoord) : String;
begin
    Result := Num(CoordToMMs(X));
end;

function XY(X, Y : TCoord) : String;
begin
    Result := MM(X) + ',' + MM(Y);
end;

function BitValue(V : Boolean) : String;
begin
    if V then Result := '1' else Result := '0';
end;

function LName(B : IPCB_Board; L : TLayer) : String;
begin
    case L of
        eTopLayer    : Result := 'F';
        eBottomLayer : Result := 'B';
        eMultiLayer  : Result := 'M';
    else Result := B.LayerName(L);
    end;
end;

function SignalName(P : IPCB_Primitive) : String;
begin
    Result := '';
    if P.Net <> nil then Result := P.Net.Name;
end;

procedure Note(Path, TextLine : String);
var L : TStringList;
begin
    L := TStringList.Create;
    try
        L.Add(TextLine);
        L.SaveToFile(Path);
    finally
        L.Free;
    end;
end;

function IterOf(B : IPCB_Board; Kind : Integer) : IPCB_BoardIterator;
var It : IPCB_BoardIterator;
begin
    It := B.BoardIterator_Create;
    It.AddFilter_ObjectSet(MkSet(Kind));
    It.AddFilter_LayerSet(AllLayers);
    It.AddFilter_Method(eProcessAll);
    Result := It;
end;

function RecordRow(B : IPCB_Board; P : IPCB_Primitive; Id : String) : String;
var S, Ref : String;
    W, H : TCoord;
begin
    Result := '';
    case P.ObjectId of
        eComponentObject :
            Result := Q(P.Name.Text) + ',' + Q(P.Pattern) + ',' + Q(LName(B,P.Layer)) + ',' +
                      XY(P.X,P.Y) + ',' + Num(P.Rotation) + ',' + BitValue(not P.Moveable);
        ePadObject : begin
            Ref := '';
            if P.InComponent then Ref := P.Component.Name.Text;
            W := P.TopXSize;
            H := P.TopYSize;
            if P.Layer = eBottomLayer then begin W := P.BotXSize; H := P.BotYSize; end;
            Result := Q(Ref) + ',' + Q(P.Name) + ',' + Q(SignalName(P)) + ',' +
                      Q(LName(B,P.Layer)) + ',' + XY(P.X,P.Y) + ',' + XY(W,H) + ',' +
                      Num(P.Rotation) + ',' + MM(P.HoleSize);
        end;
        eTrackObject, eArcObject : begin
            if P.InPolygon or P.InComponent then Exit;
            if (P.Layer < eTopLayer) or (P.Layer > eBottomLayer) then Exit;
            S := Id + ',' + Q(SignalName(P)) + ',' + Q(LName(B,P.Layer)) + ',';
            if P.ObjectId = eTrackObject then
                Result := S + XY(P.X1,P.Y1) + ',' + XY(P.X2,P.Y2) + ',' + MM(P.Width) + ',' +
                          BitValue(not P.Moveable)
            else
                Result := S + XY(P.XCenter,P.YCenter) + ',' + MM(P.Radius) + ',' +
                          Num(P.StartAngle) + ',' + Num(P.EndAngle) + ',' + MM(P.LineWidth);
        end;
        eViaObject :
            Result := Id + ',' + Q(SignalName(P)) + ',' + XY(P.X,P.Y) + ',' +
                      MM(P.HoleSize) + ',' + MM(P.Size) + ',' +
                      Q(LName(B,P.LowLayer)) + ',' + Q(LName(B,P.HighLayer));
        ePolyObject :
            Result := Id + ',' + Q(SignalName(P)) + ',' + Q(LName(B,P.Layer)) + ',' +
                      XY(P.BoundingRectangle.Left,P.BoundingRectangle.Bottom) + ',' +
                      XY(P.BoundingRectangle.Right,P.BoundingRectangle.Top);
        eRuleObject :
            Result := Id + ',' + Q(P.Name) + ',' + IntToStr(P.RuleKind) + ',' +
                      Q(P.Scope1Expression) + ',' + Q(P.Scope2Expression);
        eNetObject : Result := Id + ',' + Q(P.Name);
    end;
end;

{ Compare every table again before applying a plan. Reject stale snapshots. }
function StoreTable(L : TStringList; Path : String; Verify : Boolean) : Boolean;
var Old : TStringList;
begin
    Result := False;
    if Verify then begin
        if not FileExists(Path) then Exit;
        Old := TStringList.Create;
        try
            Old.LoadFromFile(Path);
            Result := Old.Text = L.Text;
        finally
            Old.Free;
        end;
    end else begin
        L.SaveToFile(Path);
        Result := True;
    end;
end;

function TableOf(B : IPCB_Board; Kind : Integer; Path, Header : String; Verify : Boolean) : Boolean;
var It : IPCB_BoardIterator;
    P : IPCB_Primitive;
    S : String;
    L : TStringList;
begin
    L := TStringList.Create;
    try
        L.Add(Header);
        It := IterOf(B,Kind);
        try
            P := It.FirstPCBObject;
            while P <> nil do begin
                S := RecordRow(B,P,IntToStr(L.Count));
                if S <> '' then L.Add(S);
                P := It.NextPCBObject;
            end;
        finally
            B.BoardIterator_Destroy(It);
        end;
        Result := StoreTable(L,Path,Verify);
    finally
        L.Free;
    end;
end;

function BoardEdges(B : IPCB_Board; Dir : String; Verify : Boolean) : Boolean;
var G : IPCB_GeometricPolygon;
    C : IPCB_Contour;
    AllEdges, MainEdges : TStringList;
    I, J, K, Best : Integer;
    A, MaxArea : Double;
begin
    Result := False;
    G := B.BoardOutline.BoardOutline_GeometricPolygon;
    if G = nil then Exit;
    MaxArea := 0.0;
    Best := -1;
    AllEdges := TStringList.Create;
    MainEdges := TStringList.Create;
    try
        AllEdges.Add('Contour,Id,X1_mm,Y1_mm,X2_mm,Y2_mm');
        MainEdges.Add('Id,X1_mm,Y1_mm,X2_mm,Y2_mm');
        for I := 0 to G.Count - 1 do begin
            C := G.Contour(I);
            A := 0.0;
            for J := 0 to C.Count - 1 do begin
                K := (J+1) mod C.Count;
                A := A + CoordToMMs(C.X(J))*CoordToMMs(C.Y(K)) - CoordToMMs(C.Y(J))*CoordToMMs(C.X(K));
                if (C.X(J) <> C.X(K)) or (C.Y(J) <> C.Y(K)) then
                    AllEdges.Add(IntToStr(I) + ',' + IntToStr(J+1) + ',' + XY(C.X(J),C.Y(J)) + ',' + XY(C.X(K),C.Y(K)));
            end;
            if Abs(A) > MaxArea then begin MaxArea := Abs(A); Best := I; end;
        end;
        if Best < 0 then Exit;
        C := G.Contour(Best);
        for J := 0 to C.Count - 1 do begin
            K := (J+1) mod C.Count;
            if (C.X(J) <> C.X(K)) or (C.Y(J) <> C.Y(K)) then
                MainEdges.Add(IntToStr(MainEdges.Count) + ',' + XY(C.X(J),C.Y(J)) + ',' + XY(C.X(K),C.Y(K)));
        end;
        if not StoreTable(AllEdges,Dir+'contours.csv',Verify) then Exit;
        Result := StoreTable(MainEdges,Dir+'outline.csv',Verify);
    finally
        AllEdges.Free;
        MainEdges.Free;
    end;
end;

function Capture(B : IPCB_Board; Dir, Stamp : String; Verify : Boolean) : Boolean;
var L : TStringList;
begin
    Result := False;
    L := TStringList.Create;
    try
        L.Add('Key,Value');
        L.Add('Schema,ADSNAP1');
        L.Add('Source,AD');
        L.Add('SnapshotId,' + Stamp);
        L.Add('Board,' + Q(ExtractFileName(B.FileName)));
        L.Add('Frame,AD_ABSOLUTE_MM');
        L.Add('OriginX_mm,' + MM(B.XOrigin));
        L.Add('OriginY_mm,' + MM(B.YOrigin));
        if not StoreTable(L,Dir+'metadata.csv',Verify) then Exit;
    finally
        L.Free;
    end;
    if not TableOf(B,eComponentObject,Dir+'components.csv','Ref,Footprint,Side,X_mm,Y_mm,Rotation_deg,Locked',Verify) then Exit;
    if not TableOf(B,ePadObject,Dir+'pads.csv','Ref,Pad,Net,Layer,X_mm,Y_mm,Width_mm,Height_mm,Rotation_deg,Hole_mm',Verify) then Exit;
    if not TableOf(B,eTrackObject,Dir+'tracks.csv','Id,Net,Layer,X1_mm,Y1_mm,X2_mm,Y2_mm,Width_mm,Locked',Verify) then Exit;
    if not TableOf(B,eViaObject,Dir+'vias.csv','Id,Net,X_mm,Y_mm,Hole_mm,Diameter_mm,FromLayer,ToLayer',Verify) then Exit;
    if not TableOf(B,eArcObject,Dir+'arcs.csv','Id,Net,Layer,X_mm,Y_mm,Radius_mm,Start_deg,End_deg,Width_mm',Verify) then Exit;
    if not TableOf(B,ePolyObject,Dir+'polygons.csv','Id,Net,Layer,Left_mm,Bottom_mm,Right_mm,Top_mm',Verify) then Exit;
    if not TableOf(B,eRuleObject,Dir+'rules.csv','Id,Name,Kind,Scope1,Scope2',Verify) then Exit;
    if not TableOf(B,eNetObject,Dir+'nets.csv','Id,Net',Verify) then Exit;
    Result := BoardEdges(B,Dir,Verify);
end;

procedure ExportSnapshot;
var B : IPCB_Board;
    Dir, Stamp : String;
begin
    if PCBServer = nil then Exit;
    B := PCBServer.GetCurrentPCBBoard;
    Dir := ActiveBoardPath(B);
    if Dir = '' then Exit;
    if DirectoryExists(Dir) then Exit;
    ForceDirectories(Dir);
    if not DirectoryExists(Dir) then Exit;
    Dir := Dir + '\';
    Stamp := FormatDateTime('yyyymmddhhnnsszzz',Now);
    try
        if Capture(B,Dir,Stamp,False) then
            Note(Dir+'COMPLETE.txt','ADSNAP1')
        else Note(Dir+'ERROR.txt','EXPORT_INCOMPLETE');
    except
        Note(Dir+'ERROR.txt','EXPORT_EXCEPTION');
    end;
end;

function FieldAt(Line : String; Index : Integer) : String;
var I, K : Integer;
begin
    Result := '';
    for I := 1 to Index do begin
        K := Pos(#9,Line);
        if K = 0 then Exit;
        Delete(Line,1,K);
    end;
    K := Pos(#9,Line);
    if K = 0 then Result := Line else Result := Copy(Line,1,K-1);
end;

function FieldsOK(Line : String; Count, FirstNumber : Integer) : Boolean;
var I, K, DigitCount, N : Integer;
    S : String;
    HasPoint : Boolean;
begin
    Result := False;
    N := 1;
    for I := 1 to Length(Line) do begin
        if Line[I] = #9 then N := N + 1
        else if (Ord(Line[I]) < 32) or (Ord(Line[I]) > 126) then Exit;
    end;
    if N <> Count then Exit;
    for I := 0 to N-1 do begin
        S := FieldAt(Line,I);
        if Trim(S) = '' then Exit;
        if I >= FirstNumber then begin
            if Length(S) > 20 then Exit;
            HasPoint := False;
            DigitCount := 0;
            for K := 1 to Length(S) do begin
                if (S[K] >= '0') and (S[K] <= '9') then DigitCount := DigitCount + 1
                else if (S[K] = '.') and not HasPoint then HasPoint := True
                else if (S[K] <> '-') or (K <> 1) then Exit;
            end;
            if DigitCount = 0 then Exit;
        end;
    end;
    Result := True;
end;

function ValueAt(Line : String; Index : Integer) : Double;
var S : String;
begin
    S := FieldAt(Line,Index);
    if Pos(',',FloatToStr(1.5)) > 0 then S := StringReplace(S,'.',',',MkSet(rfReplaceAll));
    Result := StrToFloat(S);
end;

function CoordAt(Line : String; Index : Integer) : TCoord;
begin
    Result := MMsToCoord(ValueAt(Line,Index));
end;

function SameCoord(Line : String; Index : Integer; Actual : TCoord) : Boolean;
begin
    Result := Abs(ValueAt(Line,Index)-CoordToMMs(Actual)) < 0.000002;
end;

function Interior(B : IPCB_Board; Line : String; I : Integer) : Boolean;
begin
    Result := False;
    if (Abs(ValueAt(Line,I)) > 5400) or (Abs(ValueAt(Line,I+1)) > 5400) then Exit;
    Result := B.BoardOutline.PointInPolygon(CoordAt(Line,I), CoordAt(Line,I+1));
end;

function NearVia(X1,Y1,D1,X2,Y2,D2 : Double) : Boolean;
begin
    Result := Sqr(X1-X2)+Sqr(Y1-Y2) <= Sqr((D1+D2)/2.0);
end;

function ViaClear(B : IPCB_Board; Plan : TStringList; N : Integer) : Boolean;
var X,Y,D : Double;
    I : Integer;
    Row : String;
    It : IPCB_BoardIterator;
    V : IPCB_Via;
begin
    Result := False;
    Row := Plan.Strings[N];
    X := ValueAt(Row,2);
    Y := ValueAt(Row,3);
    D := ValueAt(Row,5);
    if (ValueAt(Row,4) < 0.30) or (D < 0.50) or (D > 10.0) then Exit;
    if D-ValueAt(Row,4) < 0.199999999 then Exit;
    if not Interior(B,Row,2) then Exit;
    for I := 1 to N-1 do begin
        Row := Plan.Strings[I];
        if FieldAt(Row,0) = 'VIA' then
            if NearVia(X,Y,D,ValueAt(Row,2),ValueAt(Row,3),ValueAt(Row,5)) then Exit;
    end;
    It := IterOf(B,eViaObject);
    try
        V := It.FirstPCBObject;
        while V <> nil do begin
            if NearVia(X,Y,D,CoordToMMs(V.X),CoordToMMs(V.Y),CoordToMMs(V.Size)) then Exit;
            V := It.NextPCBObject;
        end;
    finally
        B.BoardIterator_Destroy(It);
    end;
    Result := True;
end;

function MatchObject(B : IPCB_Board; P : IPCB_Primitive; Row : String) : Boolean;
var Op : String;
begin
    Result := False;
    Op := FieldAt(Row,0);
    if Op = 'VIA' then begin Result := P.Name = 'GND'; Exit; end;
    if Op = 'FIND' then begin Result := P.Name.Text = FieldAt(Row,1); Exit; end;
    if LName(B,P.Layer) <> FieldAt(Row,2) then Exit;
    if Op = 'MOVE' then begin
        if P.Name.Text <> FieldAt(Row,1) then Exit;
        Result := SameCoord(Row,3,P.X) and SameCoord(Row,4,P.Y) and
                  (Abs(ValueAt(Row,5)-P.Rotation) < 0.000001);
    end else begin
        if P.InPolygon or P.InComponent then Exit;
        if SignalName(P) <> FieldAt(Row,1) then Exit;
        Result := SameCoord(Row,3,P.X1) and SameCoord(Row,4,P.Y1) and
                  SameCoord(Row,5,P.X2) and SameCoord(Row,6,P.Y2) and SameCoord(Row,7,P.Width);
    end;
end;

function TargetOf(B : IPCB_Board; Row : String) : IPCB_Primitive;
var It : IPCB_BoardIterator;
    P, Found : IPCB_Primitive;
    Kind, N : Integer;
    Op : String;
begin
    Result := nil;
    Op := FieldAt(Row,0);
    Kind := eComponentObject;
    if Op = 'TRACK' then Kind := eTrackObject;
    if Op = 'VIA' then Kind := eNetObject;
    It := IterOf(B,Kind);
    N := 0;
    try
        P := It.FirstPCBObject;
        while P <> nil do begin
            if MatchObject(B,P,Row) then begin
                N := N + 1;
                Found := P;
            end;
            P := It.NextPCBObject;
        end;
    finally
        B.BoardIterator_Destroy(It);
    end;
    if N = 1 then Result := Found;
end;

procedure LocateRef;
var B : IPCB_Board;
    Target : IPCB_Component;
    Path : String;
    L : TStringList;
begin
    if PCBServer = nil then Exit;
    B := PCBServer.GetCurrentPCBBoard;
    Path := ActiveBoardPath(B);
    if Path = '' then Exit;
    Path := Path + '\locate.txt';
    if not FileExists(Path) then Exit;
    L := TStringList.Create;
    try
        L.LoadFromFile(Path);
        if L.Count <> 1 then Exit;
        if not FieldsOK(L.Strings[0],1,1) then Exit;
        Target := TargetOf(B,'FIND' + #9 + L.Strings[0]);
        if Target = nil then Exit;
        Target.Selected := True;
        Client.SendMessage('PCB:Zoom','Action=Selected',255,Client.CurrentView);
    finally
        L.Free;
    end;
end;

function ValidateRow(B : IPCB_Board; Plan : TStringList; N : Integer; Targets : TInterfaceList) : Boolean;
var P : IPCB_Primitive;
    Prior : IPCB_Primitive;
    Op, Row, Face : String;
    I : Integer;
begin
    Result := False;
    Row := Plan.Strings[N];
    Op := FieldAt(Row,0);
    Face := FieldAt(Row,2);
    if Op = 'MOVE' then begin
        if not FieldsOK(Row,8,3) then Exit;
        if not Interior(B,Row,6) then Exit;
    end else if Op = 'TRACK' then begin
        if not FieldsOK(Row,12,3) then Exit;
        if not Interior(B,Row,8) then Exit;
        if not Interior(B,Row,10) then Exit;
        if (CoordAt(Row,8) = CoordAt(Row,10)) and (CoordAt(Row,9) = CoordAt(Row,11)) then Exit;
    end else if Op = 'VIA' then begin
        if not FieldsOK(Row,6,2) then Exit;
        if FieldAt(Row,1) <> 'GND' then Exit;
        if not ViaClear(B,Plan,N) then Exit;
    end else Exit;
    if Op <> 'VIA' then
        if (Face <> 'F') and (Face <> 'B') then Exit;
    P := TargetOf(B,Row);
    if P = nil then Exit;
    if Op <> 'VIA' then begin
        if not P.Moveable then Exit;
        for I := 0 to Targets.Count-1 do begin
            Prior := Targets.Items[I];
            if Prior.I_ObjectAddress = P.I_ObjectAddress then Exit;
        end;
    end;
    Targets.Add(P);
    Result := True;
end;

procedure RunEdit(B : IPCB_Board; P : IPCB_Primitive; Row : String);
var Op : String;
    V : IPCB_Via;
begin
    Op := FieldAt(Row,0);
    if Op = 'VIA' then begin
        V := PCBServer.PCBObjectFactory(eViaObject,eNoDimension,eCreate_Default);
        V.Mode := ePadMode_Simple;
        V.X := CoordAt(Row,2);
        V.Y := CoordAt(Row,3);
        V.HoleSize := CoordAt(Row,4);
        V.Size := CoordAt(Row,5);
        V.LowLayer := eTopLayer;
        V.HighLayer := eBottomLayer;
        V.Net := P;
        B.AddPCBObject(V);
        PCBServer.SendMessageToRobots(B.I_ObjectAddress,c_Broadcast,PCBM_BoardRegisteration,V.I_ObjectAddress);
    end else begin
        P.BeginModify;
        try
            if Op = 'MOVE' then P.MoveByXY(CoordAt(Row,6)-P.X,CoordAt(Row,7)-P.Y)
            else if Op = 'TRACK' then begin
                P.X1 := CoordAt(Row,8);
                P.Y1 := CoordAt(Row,9);
                P.X2 := CoordAt(Row,10);
                P.Y2 := CoordAt(Row,11);
            end;
        finally
            P.EndModify;
        end;
    end;
end;

procedure ApplyPlan;
var B : IPCB_Board;
    Dir, Stamp, Header, State : String;
    Plan : TStringList;
    Targets : TInterfaceList;
    I : Integer;
begin
    if PCBServer = nil then Exit;
    B := PCBServer.GetCurrentPCBBoard;
    Dir := ActiveBoardPath(B);
    if Dir = '' then Exit;
    if UpperCase(ExtractFileExt(ChangeFileExt(B.FileName,''))) <> '.WORK' then Exit;
    Dir := Dir + '\';
    if not FileExists(Dir+'COMPLETE.txt') then Exit;
    if not FileExists(Dir+'plan.tsv') then Exit;
    if FileExists(Dir+'apply.lock') then Exit;
    Plan := TStringList.Create;
    Targets := TInterfaceList.Create;
    State := 'REJECTED';
    try
        try
            Plan.LoadFromFile(Dir+'COMPLETE.txt');
            if Plan.Count <> 1 then Exit;
            if Plan.Strings[0] <> 'ADSNAP1' then Exit;
            Plan.LoadFromFile(Dir+'plan.tsv');
            if (Plan.Count < 2) or (Plan.Count > 501) then Exit;
            Header := Plan.Strings[0];
            if not FieldsOK(Header,2,1) then Exit;
            if FieldAt(Header,0) <> 'ADPLAN1' then Exit;
            Stamp := FieldAt(Header,1);
            if not Capture(B,Dir,Stamp,True) then begin State := 'STALE_SNAPSHOT'; Exit; end;
            for I := 1 to Plan.Count-1 do begin
                State := 'REJECTED_LINE_' + IntToStr(I+1);
                if not ValidateRow(B,Plan,I,Targets) then Exit;
            end;
            Note(Dir+'apply.lock',Stamp);
            State := 'PARTIAL_POSSIBLE_DISCARD_WORK_COPY';
            PCBServer.PreProcess;
            try
                for I := 1 to Plan.Count-1 do RunEdit(B,Targets.Items[I-1],Plan.Strings[I]);
            finally
                PCBServer.PostProcess;
            end;
            B.ViewManager_FullUpdate;
            State := 'IN_MEMORY_ONLY_REPOUR_DRC_REQUIRED';
        except
            State := State + '_EXCEPTION';
        end;
    finally
        Targets.Free;
        Plan.Free;
        Note(Dir+'apply-status.txt',State);
    end;
end;

{ Explicit, independent opt-in for a preconfigured, local generate container. }
procedure GenerateLocalOutJob;
var Doc : IDocument;
    Path : String;
    L : TStringList;
begin
    Doc := GetWorkspace.DM_FocusedDocument;
    if Doc = nil then Exit;
    Path := Doc.DM_FullPath;
    if UpperCase(ExtractFileExt(Path)) <> '.OUTJOB' then Exit;
    if UpperCase(ExtractFileExt(ChangeFileExt(Path,''))) <> '.WORK' then Exit;
    if not FileExists(Path) then Exit;
    if not FileExists(Path+'.allow-local') then Exit;
    if FileExists(Path+'.requested') then Exit;
    L := TStringList.Create;
    try
        L.LoadFromFile(Path+'.allow-local');
        if L.Count <> 1 then Exit;
        if L.Strings[0] <> 'LOCAL_GENERATE_ONLY' then Exit;
    finally
        L.Free;
    end;
    Note(Path+'.requested','REQUEST_ONLY_VERIFY_OUTPUTS');
    ResetParameters;
    AddStringParameter('Action','Run');
    AddStringParameter('ObjectKind','OutputBatch');
    RunProcess('WorkspaceManager:GenerateReport');
end;
