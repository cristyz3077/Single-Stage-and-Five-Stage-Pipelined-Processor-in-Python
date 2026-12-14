import os
import argparse
import copy

MemSize = 1000 # memory size, in reality, the memory size should be 2^32, but for this lab, for the space resaon, we keep it as this large number, but the memory is still 32-bit addressable.

class InsMem(object):
    def __init__(self, name, ioDir):
        self.id = name
        
        with open(os.path.join(ioDir, "imem.txt")) as im:
            self.IMem = [data.replace("\n", "") for data in im.readlines()]
            self.IMem += ["00000000"] * (MemSize - len(self.IMem)) #Fill the rest of the memory with 0s, so that the memory size is MemSize

    def readInstr(self, ReadAddress):
        #read instruction memory
        #return 32 bit hex val
        instruction = "".join((self.IMem[ReadAddress:ReadAddress+4])) #Read four consecutive bytes
        return int(instruction, 2) #convert binary string to integer

class DataMem(object):
    def __init__(self, name, ioDir):
        self.id = name
        self.ioDir = ioDir
        with open(os.path.join(ioDir, "dmem.txt")) as dm:
            self.DMem = [data.replace("\n", "") for data in dm.readlines()]
            self.DMem += ["00000000"] * (MemSize - len(self.DMem)) #Fill the rest of the memory with 0s, so that the memory size is MemSize

    def readDataMem(self, ReadAddress):
        #read data memory
        #return 32 bit hex val
        data = "".join((self.DMem[ReadAddress:ReadAddress+4])) #Read four consecutive bytes
        return int(data, 2) #convert binary string to integer
        pass
        
    def writeDataMem(self, Address, WriteData):
        # write data into byte addressable memory
        data = format(WriteData & 0xFFFFFFFF, '032b') #convert integer to 32 bit binary string
        for i in range(4):
            self.DMem[Address + i] = data[i*8:(i+1)*8] #write four consecutive bytes
        pass
                     
    def outputDataMem(self):
        resPath = os.path.join(self.ioDir, self.id + "_DmemResult.txt")
        with open(resPath, "w") as rp:
            rp.writelines([str(data) + "\n" for data in self.DMem])

class RegisterFile(object):
    def __init__(self, ioDir):
        self.outputFile = ioDir + "RFOutput.txt"
        self.Registers = [0x0 for i in range(32)]
    
    def readRF(self, Reg_addr):
        # Fill in
        return self.Registers[Reg_addr] #return the value inside the register we can to read
    
        pass
    
    def writeRF(self, Reg_addr, Wrt_reg_data):
        # Fill in
        if Reg_addr != 0: # Register x0 must always be 0, so we don't write to it
            self.Registers[Reg_addr] = Wrt_reg_data & 0xFFFFFFFF #write the value to the register, and make sure it's 32 bits
        pass
         
    def outputRF(self, cycle):
        lines = ["-" * 70 + "\n",
                "State of RF after executing cycle: " + str(cycle) + "\n"]

        lines += [format(v & 0xFFFFFFFF, "032b") + "\n"
                for v in self.Registers]

        with open(self.outputFile, "w" if cycle == 0 else "a") as f:
            f.writelines(lines)
#Instruction decoder (R-type)
def decode_field(instruction):
    opcode = instruction & 0x7F
    rd = (instruction >> 7) & 0x1F
    funct3 = (instruction >> 12) & 0x7
    rs1 = (instruction >> 15) & 0x1F
    rs2 = (instruction >> 20) & 0x1F
    funct7 = (instruction >> 25) & 0x7F
    return opcode, rd, funct3, rs1, rs2, funct7

#sign extend for python
def sign_extend(value, bits):
    if value & (1 << (bits - 1)):
        value -= 1 << bits
    return value

#immediate generaator 
def get_immediate(instruction, opcode):
    #I-type: ADDI, XORI, ORI, ANDI, LW
    if opcode == 0x13 or opcode == 0x03:
        imm = (instruction >> 20) & 0xFFF
        return sign_extend(imm, 12)
    #S-type: SW
    elif opcode == 0x23:
        imm_high = (instruction >> 25) & 0x7F
        imm_low = (instruction >> 7) & 0x1F
        imm = (imm_high << 5) | imm_low
        return sign_extend(imm, 12)
    #B-type : BEQ, BNE
    elif opcode == 0x63:
        imm_12 = (instruction >> 31) & 0x1
        imm_11 = (instruction >> 7) & 0x1
        imm_10_5 = (instruction >> 25) & 0x3F
        imm_4_1 = (instruction >> 8) & 0xF
        imm = (imm_12 << 12) | (imm_11 << 11) | (imm_10_5 << 5) | (imm_4_1 << 1)
        return sign_extend(imm, 13)
    # J-type : JAL
    elif opcode == 0x6F:
        imm_20 = (instruction >> 31) & 0x1
        imm_10_1 = (instruction >>21) & 0x3FF
        imm_11 = (instruction >>20) & 0x1
        imm_19_12 = (instruction >>12) & 0xFF
        imm = (imm_20 << 20) | (imm_19_12 << 12) | (imm_11 << 11) | (imm_10_1 << 1)
        return sign_extend(imm, 21)
    else:
        return 0

#alu
def alu(a, b, alu_op):
    if alu_op == 0:
        result = a + b 
    elif alu_op == 1:
        result = a - b
    elif alu_op == 2:
        result = a ^ b
    elif alu_op == 3:
        result = a | b
    elif alu_op == 4:
        result = a & b
    else:
        result = 0
    return result & 0xFFFFFFFF #return 32 bit result

#control unit (same opcode and funct3, so need funct 7 to distinguish them)
def get_alu_op(opcode, funct3, funct7):
    #R-type
    if opcode == 0x33:
        if funct3 == 0x0:
            if funct7 == 0x20:
                return 1 #SUB
            else:
                return 0 #ADD
        elif funct3 == 0x4:
            return 2 #XOR
        elif funct3 == 0x6:
            return 3 #OR
        elif funct3 == 0x7:
            return 4 #AND
    #I-type 
    elif opcode == 0x13:
        if funct3 == 0x0:
            return 0 #addi
        elif funct3 == 0x4:
            return 2 #xori
        elif funct3 == 0x6:
            return 3 #ori
        elif funct3 == 0x7:
            return 4 #andi
    #LW, SW, JAL
    elif opcode == 0x03 or opcode == 0x23 or opcode == 0x6F:
        return 0 #add for address calculation
    return 0 #default

def get_control_signals(opcode):
    #register write enable
    wrt_enable = 0
    if opcode == 0x33 or opcode == 0x13 or opcode == 0x03 or opcode == 0x6F: #R-type, I-type, LW, JAL
        wrt_enable = 1
    #memory read enable 
    rd_mem = 0
    if opcode == 0x03: #LW
        rd_mem = 1
    #memory write enable
    wrt_mem = 0
    if opcode == 0x23: #SW
        wrt_mem = 1
    #ALU input selection 
    is_I_type = False
    if opcode == 0x13 or opcode == 0x03 or opcode == 0x23 or opcode == 0x6F: #I-type, LW, SW, JAL
        is_I_type = True
    return wrt_enable, rd_mem, wrt_mem, is_I_type



class State(object):
    def __init__(self):
        self.IF = {"nop": False, "PC": 0}
        self.ID = {"nop": True, "Instr": 0}
        self.EX = {"nop": True, "Instr": 0,"Read_data1": 0, "Read_data2": 0, "Imm": 0, "Rs": 0, "Rt": 0, "Wrt_reg_addr": 0, "is_I_type": False, "rd_mem": 0, 
                   "wrt_mem": 0, "alu_op": 0, "wrt_enable": 0}
        self.MEM = {"nop": True, "ALUresult": 0, "Store_data": 0, "Rs": 0, "Rt": 0, "Wrt_reg_addr": 0, "rd_mem": 0, 
                   "wrt_mem": 0, "wrt_enable": 0}
        self.WB = {"nop": True, "Wrt_data": 0, "Rs": 0, "Rt": 0, "Wrt_reg_addr": 0, "wrt_enable": 0}

class Core(object):
    def __init__(self, ioDir, imem, dmem):
        self.myRF = RegisterFile(ioDir)
        self.cycle = 0
        self.halted = False
        self.ioDir = ioDir
        self.state = State()
        self.nextState = State()
        self.ext_imem = imem
        self.ext_dmem = dmem
        self.num_instructions = 0

class SingleStageCore(Core):
    def __init__(self, ioDir, imem, dmem):
        super(SingleStageCore, self).__init__(os.path.join(ioDir, "SS_"), imem, dmem)
        self.opFilePath = os.path.join(ioDir, "SS_StateResult.txt")

    def step(self):
        # Your implementation
        self.nextState = copy.deepcopy(self.state)
        #IF
        PC = self.state.IF["PC"] #retrieve the current PC from the IF dictinary 
        instruction = self.ext_imem.readInstr(PC)
        #ID
        opcode, rd, funct3, rs1, rs2, funct7 = decode_field(instruction)
        self.num_instructions += 1
        #Handle HALT 
        if opcode == 0x7F:
            self.nextState.IF["nop"] = True 
            self.halted = True 
        else:
            #Normal instruction processing 
            Read_data1 = self.myRF.readRF(rs1)
            Read_data2 = self.myRF.readRF(rs2)
            #Generate immediate value
            Imm = get_immediate(instruction, opcode)
            #Generate control signals
            alu_op = get_alu_op(opcode, funct3, funct7)
            wrt_enable, rd_mem, wrt_mem, is_I_type = get_control_signals(opcode)
        #EX
        #Select ALU inputs
            operand1 = Read_data1
            if is_I_type == True:
                operand2 = Imm
            else:
                operand2 = Read_data2

        #Special ALU inpputs for JAL 
            if opcode == 0x6F: #JAL
                operand1 = PC 
                operand2 = 4 #PC + 4
        #ALU operation
            ALUresult = alu(operand1, operand2, alu_op)
        #Default next PC is PC + 4
            next_PC = PC + 4
        #Handle branch instructions
            if opcode == 0x63:
                #BEQ
                if funct3 == 0x0:
                    if Read_data1 == Read_data2:
                        next_PC = PC + Imm
                #BNE
                elif funct3 == 0x1:
                    if Read_data1 != Read_data2:
                        next_PC = PC + Imm
                #JAL
            elif opcode == 0x6F:
                next_PC = PC + Imm
            self.nextState.IF["PC"] = next_PC & 0xFFFFFFFF #Update the next PC in the IF dictionary
            #MEM
            if rd_mem == 1:
                Wrt_data = self.ext_dmem.readDataMem(ALUresult)
            elif wrt_mem == 1:
                self.ext_dmem.writeDataMem(ALUresult, Read_data2)
            else:
                Wrt_data = ALUresult
            #WB
            if wrt_enable == 1:
                self.myRF.writeRF(rd, Wrt_data)
            
        self.myRF.outputRF(self.cycle) # dump RF
        self.printState(self.nextState, self.cycle) # print states after executing cycle 0, cycle 1, cycle 2 ... 
            
        self.state = self.nextState #The end of the cycle and updates the current state with the values calculated in this cycle
        self.cycle += 1

    def printState(self, state, cycle):
        printstate = ["-"*70+"\n", "State after executing cycle: " + str(cycle) + "\n"]
        printstate.append("IF.nop: " + str(state.IF["nop"]) + "\n")
        printstate.append("IF.PC: " + str(state.IF["PC"]) + "\n")
        
        if(cycle == 0): perm = "w"
        else: perm = "a"
        with open(self.opFilePath, perm) as wf:
            wf.writelines(printstate)
# phase 2 stuff
class FiveStageCore(Core):
    def __init__(self, ioDir, imem, dmem):
        super(FiveStageCore, self).__init__(os.path.join(ioDir, "FS_"), imem, dmem)
        self.opFilePath = os.path.join(ioDir, "FS_StateResult.txt")

    def step(self):
        self.nextState = copy.deepcopy(self.state)
        stall = False 
        branch_taken = False
        branch_target = 0
        # --------------------- WB stage ---------------------
        if not self.state.WB["nop"]:
            self.num_instructions += 1
            if self.state.WB["wrt_enable"]:
                self.myRF.writeRF(
                    self.state.WB["Wrt_reg_addr"],
                    self.state.WB["Wrt_data"]
                )
        # --------------------- MEM stage --------------------
        if not self.state.MEM["nop"]:
            if self.state.MEM["rd_mem"]: #if we need to read from memory
                address = self.state.MEM["ALUresult"]
                Wrt_data = self.ext_dmem.readDataMem(address)
            elif self.state.MEM["wrt_mem"]:
                address = self.state.MEM["ALUresult"]
                data = self.state.MEM["Store_data"]
                self.ext_dmem.writeDataMem(address, data)
                Wrt_data = address
            else:
                Wrt_data = self.state.MEM["ALUresult"]
            self.nextState.WB["nop"] = False
            self.nextState.WB["Wrt_data"] = Wrt_data
            self.nextState.WB["Wrt_reg_addr"] = self.state.MEM["Wrt_reg_addr"]
            self.nextState.WB["wrt_enable"] = self.state.MEM["wrt_enable"]
            self.nextState.WB["Rs"] = self.state.MEM["Rs"]
            self.nextState.WB["Rt"] = self.state.MEM["Rt"]
        else:
            self.nextState.WB["nop"] = True
        # --------------------- EX stage ---------------------
        if not self.state.EX["nop"]:
            operand1 = self.state.EX["Read_data1"]
            if self.state.EX["is_I_type"]:
                operand2 = self.state.EX["Imm"]
            else:
                operand2 = self.state.EX["Read_data2"]
            alu_op = self.state.EX["alu_op"]
            ALUresult = alu(operand1, operand2, alu_op)
            self.nextState.MEM["nop"] = False
            self.nextState.MEM["ALUresult"] = ALUresult
            self.nextState.MEM["Store_data"] = self.state.EX["Read_data2"]
            self.nextState.MEM["Rs"] = self.state.EX["Rs"]
            self.nextState.MEM["Rt"] = self.state.EX["Rt"]
            self.nextState.MEM["Wrt_reg_addr"] = self.state.EX["Wrt_reg_addr"]
            self.nextState.MEM["rd_mem"] = self.state.EX["rd_mem"]
            self.nextState.MEM["wrt_mem"] = self.state.EX["wrt_mem"]
            self.nextState.MEM["wrt_enable"] = self.state.EX["wrt_enable"]
        else:
            self.nextState.MEM["nop"] = True
        # --------------------- ID stage ---------------------
        if not self.state.ID["nop"]:
            instruction = self.state.ID["Instr"]
            opcode, rd, funct3, rs1, rs2, funct7 = decode_field(instruction)
            #Determine which source register are used 
            uses_rs1 = opcode in (0x33, 0x13, 0x03, 0x23, 0x63)
            uses_rs2 = opcode in (0x33, 0x23, 0x63)
            #check for a load-use hazard
            if not self.state.EX["nop"]:
                if self.state.EX["rd_mem"]:
                    ex_rd = self.state.EX["Wrt_reg_addr"]
                    if ex_rd != 0:
                        if uses_rs1 and ex_rd == rs1:
                            stall = True
                        if uses_rs2 and ex_rd == rs2:
                            stall = True
            read_data1 = self.myRF.readRF(rs1)
            read_data2 = self.myRF.readRF(rs2)
            #MEM to ID forwarding
            if not self.state.MEM["nop"]:
                if self.state.MEM["wrt_enable"]:
                    mem_rd = self.state.MEM["Wrt_reg_addr"]
                    if mem_rd != 0:
                        if uses_rs1 and mem_rd == rs1:
                            read_data1 = self.nextState.WB["Wrt_data"]
                        if uses_rs2 and mem_rd == rs2:
                            read_data2 = self.nextState.WB["Wrt_data"]
            #EX to ID forwarding
            if not self.state.EX["nop"]:
                if self.state.EX["wrt_enable"]:
                    if not self.state.EX["rd_mem"]:
                        ex_rd = self.state.EX["Wrt_reg_addr"]
                        #Forward only if the destination is not X0
                        if ex_rd != 0:
                            if uses_rs1 and ex_rd == rs1:
                                read_data1 = self.nextState.MEM["ALUresult"]
                            if uses_rs2 and ex_rd == rs2:
                                read_data2 = self.nextState.MEM["ALUresult"]
            Imm = get_immediate(instruction, opcode)
            alu_op = get_alu_op(opcode, funct3, funct7)
            wrt_enable, rd_mem, wrt_mem, is_I_type = get_control_signals(opcode)
            #Resolve branch conditions in ID
            if not stall:
                if opcode == 0x63: #Branch instructions
                    if funct3 == 0x0: #BEQ
                        branch_taken = (read_data1 == read_data2)
                    elif funct3 == 0x1: #BNE
                        branch_taken = (read_data1 != read_data2)
                    #calcualte the branch target 
                    if branch_taken:
                        branch_PC = self.state.IF["PC"] - 4
                        branch_target = branch_PC + Imm
                elif opcode == 0x6F: #JAL
                    branch_taken = True
                    branch_PC = self.state.IF["PC"] - 4
                    branch_target = branch_PC + Imm
                    #prepare operands for the return address 
                    read_data1 = branch_PC
                    Imm = 4
            self.nextState.EX["nop"] = False
            self.nextState.EX["Instr"] = instruction
            self.nextState.EX["Read_data1"] = read_data1
            self.nextState.EX["Read_data2"] = read_data2
            self.nextState.EX["Imm"] = Imm
            self.nextState.EX["Rs"] = rs1
            self.nextState.EX["Rt"] = rs2
            self.nextState.EX["Wrt_reg_addr"] = rd
            self.nextState.EX["is_I_type"] = is_I_type
            self.nextState.EX["rd_mem"] = rd_mem
            self.nextState.EX["wrt_mem"] = wrt_mem
            self.nextState.EX["alu_op"] = alu_op
            self.nextState.EX["wrt_enable"] = wrt_enable
            #Insert a bubble when a load-use hazard occurs 
            if stall:
                self.nextState.EX["nop"] = True
        else:
            self.nextState.EX["nop"] = True
        # --------------------- IF stage ---------------------
        if stall: 
            self.nextState.IF = copy.deepcopy(self.state.IF) #stall the IF stage
            self.nextState.ID = copy.deepcopy(self.state.ID) #stall the ID stage
        #Flush the wrong instruction and redirect PC 
        elif branch_taken:
            self.nextState.IF["PC"] = branch_target & 0xFFFFFFFF
            self.nextState.ID["nop"] = True 
        elif not self.state.IF["nop"]:
            PC = self.state.IF["PC"]
            instruction = self.ext_imem.readInstr(PC)
            opcode = instruction & 0x7F
            if opcode == 0x7F: # HALT instruction
                self.num_instructions += 1 # count HALT
                self.nextState.IF["nop"] = True
                self.nextState.ID["nop"] = True
            else:
                self.nextState.ID["Instr"] = instruction
                self.nextState.ID["nop"] = False
                self.nextState.IF["PC"] = PC + 4
        else:
            self.nextState.ID["nop"] = True

        
        if (self.nextState.IF["nop"] and 
            self.nextState.ID["nop"] and 
            self.nextState.EX["nop"] and 
            self.nextState.MEM["nop"] and 
            self.nextState.WB["nop"]):
                self.halted = True
        
        self.myRF.outputRF(self.cycle) # dump RF
        self.printState(self.nextState, self.cycle) # print states after executing cycle 0, cycle 1, cycle 2 ... 
        
        self.state = self.nextState #The end of the cycle and updates the current state with the values calculated in this cycle
        self.cycle += 1

    def printState(self, state, cycle):
        printstate = ["-"*70+"\n", "State after executing cycle: " + str(cycle) + "\n"]
        printstate.extend(["IF." + key + ": " + str(val) + "\n" for key, val in state.IF.items()])
        printstate.append("ID.nop: " + str(state.ID["nop"]) + "\n")
        printstate.append("ID.Instr: " + format(state.ID["Instr"], "032b") + "\n")
        for key, val in state.EX.items():
            if key in ("Instr", "Read_data1", "Read_data2", "Imm"):
                val = format(val & 0xFFFFFFFF, "032b")
            elif key in ("Rs", "Rt", "Wrt_reg_addr"):
                val = format(val, "05b")
            elif key == "alu_op":
                val = format(val, "03b")
            else:
                val = str(val)

            printstate.append("EX." + key + ": " + val + "\n")
        for key, val in state.MEM.items():
            if key in ("ALUresult", "Store_data"):
                val = format(val & 0xFFFFFFFF, "032b")
            elif key in ("Rs", "Rt", "Wrt_reg_addr"):
                val = format(val, "05b")
            else:
                val = str(val)

            printstate.append("MEM." + key + ": " + val + "\n")
        for key, val in state.WB.items():
            if key == "Wrt_data":
                val = format(val & 0xFFFFFFFF, "032b")
            elif key in ("Rs", "Rt", "Wrt_reg_addr"):
                val = format(val, "05b")
            else:
                val = str(val)

            printstate.append("WB." + key + ": " + val + "\n")

        if(cycle == 0): perm = "w"
        else: perm = "a"
        with open(self.opFilePath, perm) as wf:
            wf.writelines(printstate)

if __name__ == "__main__":
     
    #parse arguments for input file location
    parser = argparse.ArgumentParser(description='RV32I processor')
    parser.add_argument('--iodir', default="", type=str, help='Directory containing the input files.')
    args = parser.parse_args()

    ioDir = os.path.abspath(args.iodir)
    print("IO Directory:", ioDir)

    imem = InsMem("Imem", ioDir)
    dmem_ss = DataMem("SS", ioDir)
    dmem_fs = DataMem("FS", ioDir)
    
    ssCore = SingleStageCore(ioDir, imem, dmem_ss)
    fsCore = FiveStageCore(ioDir, imem, dmem_fs)

    while(True):
        if not ssCore.halted:
            ssCore.step()
        
        if not fsCore.halted:
            fsCore.step()

        if ssCore.halted and fsCore.halted:
            break
    
    # dump SS and FS data mem.
    dmem_ss.outputDataMem()
    dmem_fs.outputDataMem()

    #Calculate single-stage performace 
    ss_cpi = ssCore.cycle / ssCore.num_instructions 
    ss_ipc = ssCore.num_instructions / ssCore.cycle

    #Calculate five-stage performance
    fs_cpi = fsCore.cycle / fsCore.num_instructions
    fs_ipc = fsCore.num_instructions / fsCore.cycle

    #Following the output requried from the instruction with the -------
    metrics_path = os.path.join(ioDir, "PerformanceMetrics.txt")
    with open(metrics_path, "w") as f:
        f.write("Single Stage Core Performance Metrics-----------------------------\n")
        f.write("Number of cycles taken: " + str(ssCore.cycle) + "\n")
        f.write("Total Number of Instructions: " + str(ssCore.num_instructions) + "\n")
        f.write("Cycles per instruction: " + format(ss_cpi, ".5f") + "\n")
        f.write("Instructions per cycle: " + format(ss_ipc, ".5f") + "\n\n")

        f.write("Five Stage Core Performance Metrics-----------------------------\n")
        f.write("Number of cycles taken: " + str(fsCore.cycle) + "\n")
        f.write("Total Number of Instructions: " + str(fsCore.num_instructions) + "\n")
        f.write("Cycles per instruction: " + format(fs_cpi, ".5f") + "\n")
        f.write("Instructions per cycle: " + format(fs_ipc, ".5f") + "\n")

    with open(metrics_path, "r") as f:
        print(f.read())
